from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Horizontal gene transfer (HGT) screen for a bacterial genome or metagenome-assembled genome, by sequence "
    "composition: genes that arrived recently from another species still carry the donor's GC content and codon "
    "usage. For every protein-coding gene it computes GC%, GC at third codon positions (GC3) and the codon-usage "
    "distance from the genome's own average (Karlin's B), turns them into z-scores, flags atypical genes and "
    "merges runs of neighbouring atypical genes into candidate genomic islands (prophages, pathogenicity islands, "
    "integrative elements). Input: one row per gene with its nucleotide sequence (e.g. a Prokka/Bakta .ffn joined "
    "to its .gff) and position. Compositional methods miss old or GC-matched transfers; confirm candidates with "
    "phylogeny or by looking for integrases, transposases and tRNA sites at the edges."
)
PARAMS = {
    "gene": "required: gene / locus tag column",
    "sequence": "required: coding nucleotide sequence column (start to stop codon, sense strand)",
    "start": "required: gene start position (bp)",
    "end": "optional: gene end position",
    "contig": "optional: contig / chromosome column (islands never span contigs)",
    "name": "optional: gene name or product column, listed per island (helps spot integrases, transposases)",
    "z": "z-score above which a gene is atypical (default 1.5)",
    "min_genes": "minimum atypical genes in an island (default 4)",
    "window": "look-ahead in genes when chaining atypical genes into an island (default 3: gaps of up to 2 typical genes)",
    "min_length": "skip genes shorter than this many bp (default 300)",
}
REQUIRES = ["numpy"]

_BASES = "TCAG"
_CODONS = [a + b + c for a in _BASES for b in _BASES for c in _BASES]
_CODE = dict(zip(_CODONS, "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"))


def _codon_counts(seq):
    s = str(seq).upper().replace("U", "T")
    n = len(s) - len(s) % 3
    v = np.zeros(64)
    idx = {c: i for i, c in enumerate(_CODONS)}
    for i in range(0, n, 3):
        j = idx.get(s[i:i + 3])
        if j is not None:
            v[j] += 1
    return v


def _karlin_b(f, g, aa_groups):
    """Codon usage difference B(f|g) (Karlin, Mrazek & Campbell 1998), weighted by f's amino-acid frequencies."""
    tot = f.sum()
    if tot == 0:
        return np.nan
    b = 0.0
    for idxs in aa_groups:
        fa, ga = f[idxs].sum(), g[idxs].sum()
        if fa == 0 or ga == 0:
            continue
        b += (fa / tot) * np.abs(f[idxs] / fa - g[idxs] / ga).sum()
    return b


def _z(x):
    x = np.asarray(x, float)
    med = np.nanmedian(x)
    mad = np.nanmedian(np.abs(x - med)) * 1.4826
    return (x - med) / (mad if mad > 0 else np.nanstd(x) or 1)


def run(df, p, tables=None):
    summary = {"analysis": "hgt_islands", "method": "compositional (GC, GC3, codon usage B)"}
    g, sq, st, en, ct, nm = (p.get(k) for k in ("gene", "sequence", "start", "end", "contig", "name"))
    require(df, g, sq, st, en, ct, nm)
    df = df.copy()
    df[st] = numeric(df, st, summary)
    df = drop_na(df, [g, sq, st], summary)
    df["_len"] = df[sq].astype(str).str.len()
    short = int((df["_len"] < int(p.get("min_length", 300))).sum())
    df = df[df["_len"] >= int(p.get("min_length", 300))]
    if short:
        summary.setdefault("notes", []).append(f"{short} genes shorter than {p.get('min_length', 300)} bp skipped")
    if len(df) < 100:
        raise AnalysisError("Need at least ~100 protein-coding genes to learn the genome's typical composition.")
    if (df["_len"] == 10_000).mean() > 0.01:
        summary.setdefault("warnings", []).append(
            "some sequences are exactly 10,000 bp: they may be truncated by the reader (max_sequence_chars)")
    counts = np.vstack([_codon_counts(s) for s in df[sq]])
    stops = [i for i, c in enumerate(_CODONS) if _CODE[c] == "*"]
    counts[:, stops] = 0
    seqs = df[sq].astype(str).str.upper()
    gc = seqs.map(lambda s: (s.count("G") + s.count("C")) / max(len(s), 1) * 100).to_numpy()
    gc3 = seqs.map(lambda s: (s[2::3].count("G") + s[2::3].count("C")) / max(len(s[2::3]), 1) * 100).to_numpy()
    genome = counts.sum(axis=0)
    groups = {}
    for i, c in enumerate(_CODONS):
        if _CODE[c] != "*":
            groups.setdefault(_CODE[c], []).append(i)
    aa_groups = [np.array(v) for v in groups.values() if len(v) > 1]
    B = np.array([_karlin_b(counts[i], genome, aa_groups) for i in range(len(df))])
    # Highly expressed genes (ribosomal proteins, elongation factors) have their own strong codon bias and are
    # the classic false positive. Following Karlin & Mrazek, a gene only counts as codon-atypical when it is far
    # from BOTH the genome average and the ribosomal-protein codon usage.
    if nm:
        rp = df[nm].astype(str).str.match(r"^(rp[lsm][A-Z]|RP[LS]\d|tuf[AB]|fus[A]|tsf)").to_numpy()
    else:
        rp = np.zeros(len(df), bool)
    if rp.sum() >= 20:
        B_rp = np.array([_karlin_b(counts[i], counts[rp].sum(axis=0), aa_groups) for i in range(len(df))])
        B_eff = np.minimum(B, B_rp)
        summary["highly_expressed_reference"] = f"{int(rp.sum())} ribosomal-protein / elongation-factor genes"
    else:
        B_eff = B
        summary.setdefault("warnings", []).append(
            "no ribosomal-protein genes recognised by name (rpl*/rps*/rpm*), so highly expressed genes may be "
            "flagged as atypical; give `name` with gene names to avoid this")
    zgc, zgc3, zb = _z(gc), _z(gc3), _z(B_eff)
    # atypical = unusual codon usage OR unusual GC3 (in either direction), whichever is larger
    score = np.nanmax(np.vstack([np.abs(zgc3), zb]), axis=0)
    out = pd.DataFrame({"gene": df[g].astype(str).to_numpy(), "start": df[st].astype("int64").to_numpy(),
                        "length": df["_len"].to_numpy(), "gc": gc.round(2), "gc3": gc3.round(2),
                        "codon_b": B.round(4), "z_gc": zgc.round(3), "z_gc3": zgc3.round(3),
                        "z_codon": zb.round(3), "hgt_score": score.round(3)})
    if en:
        out["end"] = pd.to_numeric(df[en], errors="coerce").to_numpy()
    out["contig"] = df[ct].astype(str).to_numpy() if ct else "genome"
    if nm:
        out["name"] = df[nm].astype(str).to_numpy()
    zt = float(p.get("z", 1.5))
    out["atypical"] = out["hgt_score"] > zt
    out = out.sort_values(["contig", "start"]).reset_index(drop=True)
    out["island"] = None
    mg, win = int(p.get("min_genes", 4)), int(p.get("window", 3))
    islands = []
    for c, sub in out.groupby("contig", sort=False):
        idx = sub.index.to_numpy()
        flag = sub["atypical"].to_numpy()
        i = 0
        while i < len(idx):
            if not flag[i]:
                i += 1
                continue
            j, last = i, i
            while j + 1 < len(idx) and flag[j + 1: j + 1 + win].any():
                j = j + 1 + int(np.argmax(flag[j + 1: j + 1 + win]))
                last = j
            members = idx[i:last + 1]
            n_at = int(flag[i:last + 1].sum())
            if n_at >= mg:
                iid = f"island_{len(islands) + 1}"
                out.loc[members, "island"] = iid
                blk = out.loc[members]
                rec = {"island": iid, "contig": c, "start": int(blk["start"].min()),
                       "end": int(blk["end"].max() if "end" in blk else blk["start"].max()),
                       "genes": int(len(blk)), "atypical_genes": n_at, "mean_gc": round(float(blk["gc"].mean()), 2),
                       "mean_hgt_score": round(float(blk["hgt_score"].mean()), 3)}
                rec["length_kb"] = round((rec["end"] - rec["start"]) / 1000, 1)
                if nm:
                    names = [x for x in blk["name"] if x and x not in ("None", "nan")]
                    rec["gene_names"] = ", ".join(names[:40])
                    mob = [x for x in names if any(k in x.lower() for k in
                                                   ("int", "transpos", "ins", "phage", "tra", "xis", "recomb", "rhs"))]
                    rec["mobility_genes"] = ", ".join(mob[:15])
                islands.append(rec)
            i = last + 1
    isl = pd.DataFrame(islands)
    out["genome_gc"] = round(float(np.mean(gc)), 2)
    res = {"main": out}
    if len(isl):
        res["islands"] = isl.sort_values("genes", ascending=False)
    summary.update({
        "genes": int(len(out)), "genome_mean_gc": rnd(np.mean(gc), 4), "genome_mean_gc3": rnd(np.mean(gc3), 4),
        "atypical_genes": int(out["atypical"].sum()), "atypical_pct": rnd(100 * out["atypical"].mean(), 3),
        "z_threshold": zt, "islands": int(len(isl)),
        "genes_in_islands": int(out["island"].notna().sum()),
        "largest_islands": [{k: r[k] for k in ("island", "start", "end", "genes", "mean_gc") + (("mobility_genes",) if nm else ())}
                            for r in (isl.sort_values("genes", ascending=False).head(8).to_dict("records") if len(isl) else [])],
    })
    summary.setdefault("notes", []).append(
        "islands are candidates: check them for integrase/transposase genes, tRNA genes at the edges and phage "
        "genes; GC-rich or ancient transfers are missed by composition alone")
    return res, summary
