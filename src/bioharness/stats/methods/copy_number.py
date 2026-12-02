from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Copy-number calling for tumour DNA (WGS/WES/panel/arrays). Input is log2 copy ratios, either SEGMENTS "
    "(sample, chrom, start, end, log2 / seg.mean, as in .seg or CNVkit .cns files) or BINS (one row per target or "
    "window, as in CNVkit .cnr); bins are first segmented with circular-binary-style segmentation. Each segment "
    "gets an estimated copy number (optionally corrected for tumour purity and ploidy) and a call: deep deletion, "
    "loss, neutral, gain or amplification. With a gene table (extra_sql genes: gene, chrom, start, end) it reports "
    "per-gene copy number per sample and the share of samples gaining or losing each gene. Also returns genome-wide "
    "gain/loss frequencies in 1 Mb bins and the fraction of the genome altered per sample."
)
PARAMS = {
    "sample": "sample column (optional when there is one sample)",
    "chrom / start / end": "required: genomic position columns (chromosome names with or without 'chr')",
    "log2": "required: log2 copy ratio column (seg.mean, log2)",
    "input": "auto (default) | segments | bins. auto: bins when rows are many and short per sample",
    "weight": "optional bin weight column (bins input), e.g. CNVkit weight",
    "gain / loss": "log2 thresholds for gain / loss (default 0.2 / -0.2)",
    "amp / deep_del": "log2 thresholds for amplification / deep deletion (default 0.8 / -1.0)",
    "purity": "optional tumour purity 0-1 to correct copy-number estimates (default 1)",
    "ploidy": "baseline ploidy (default 2)",
    "genes": "optional list of gene names to keep from the gene table (default all; per-sample rows only when <= 500 genes)",
    "min_bins": "minimum bins per segment when segmenting (default 5)",
    "alpha": "significance for accepting a change point when segmenting (default 0.01)",
    "exclude_sex_chromosomes": "leave chrX/chrY out of frequencies and fraction altered (default true)",
}
REQUIRES = ["scipy"]

_CHROM_ORDER = {str(i): i for i in range(1, 23)} | {"X": 23, "Y": 24, "M": 25, "MT": 25}


def _chrom_key(c):
    c = str(c).replace("chr", "").replace("Chr", "")
    return _CHROM_ORDER.get(c, 26), c


def _norm_chrom(c):
    c = str(c).replace("chr", "").replace("Chr", "")
    return {"23": "X", "24": "Y"}.get(c, c)


def _segment(x, w, min_bins, alpha):
    """Recursive binary segmentation of one chromosome (weighted t-test for the best split), CBS-style."""
    out = []
    n_tests = [0]

    def best_split(lo, hi):
        y, ww = x[lo:hi], w[lo:hi]
        n = hi - lo
        if n < 2 * min_bins:
            return None
        cw, cy = np.cumsum(ww), np.cumsum(ww * y)
        tot_w, tot_y = cw[-1], cy[-1]
        k = np.arange(min_bins, n - min_bins + 1)
        lw, ly = cw[k - 1], cy[k - 1]
        rw, ry = tot_w - lw, tot_y - ly
        diff = ly / lw - ry / rw
        resid = y - np.average(y, weights=ww)
        s2 = max(np.sum(ww * resid ** 2) / tot_w, 1e-6)
        t = np.abs(diff) / np.sqrt(s2 * (1 / lw + 1 / rw))
        i = int(np.argmax(t))
        return lo + int(k[i]), float(t[i]), n

    def rec(lo, hi):
        r = best_split(lo, hi)
        if r is not None:
            cut, t, n = r
            n_tests[0] += 1
            # Bonferroni over candidate split points within this stretch, two-sided
            p = min(1.0, 2 * stats.t.sf(t, df=max(n - 2, 1)) * max(n - 2 * min_bins, 1))
            if p < alpha:
                rec(lo, cut)
                rec(cut, hi)
                return
        out.append((lo, hi))

    rec(0, len(x))
    out.sort()
    return out


def _segments_from_bins(df, s, ch, st, en, lg, wt, min_bins, alpha, summary):
    rows = []
    for (sm, c), g in df.groupby([s, ch], sort=False):
        g = g.sort_values(st)
        x = g[lg].to_numpy(float)
        w = g[wt].to_numpy(float) if wt else np.ones(len(g))
        w = np.where(np.isfinite(w) & (w > 0), w, 1e-3)
        ok = np.isfinite(x)
        g, x, w = g[ok], x[ok], w[ok]
        if not len(g):
            continue
        for lo, hi in _segment(x, w, int(min_bins), float(alpha)):
            rows.append({s: sm, ch: c, st: int(g[st].iloc[lo]), en: int(g[en].iloc[hi - 1]),
                         lg: float(np.average(x[lo:hi], weights=w[lo:hi])), "n_bins": hi - lo})
    out = pd.DataFrame(rows)
    # merge neighbours whose means differ by less than 0.1 (over-segmentation of noisy bins)
    merged = []
    for (sm, c), g in out.groupby([s, ch], sort=False):
        cur = None
        for r in g.sort_values(st).to_dict("records"):
            if cur and abs(r[lg] - cur[lg]) < 0.1:
                tot = cur["n_bins"] + r["n_bins"]
                cur[lg] = (cur[lg] * cur["n_bins"] + r[lg] * r["n_bins"]) / tot
                cur[en], cur["n_bins"] = r[en], tot
            else:
                if cur:
                    merged.append(cur)
                cur = dict(r)
        merged.append(cur)
    summary["segmentation"] = {"bins": int(len(df)), "segments": len(merged),
                               "method": "recursive binary segmentation, weighted t-test, Bonferroni alpha "
                                         f"{alpha}, min {min_bins} bins, neighbours within 0.1 log2 merged"}
    return pd.DataFrame(merged)


def _copies(lg, purity, ploidy):
    r = np.power(2.0, lg)
    if purity >= 0.999:
        return ploidy * r
    return np.clip((r * (purity * ploidy + 2 * (1 - purity)) - 2 * (1 - purity)) / purity, 0, None)


def run(df, p, tables=None):
    summary = {"analysis": "copy_number"}
    s, ch, st, en, lg = p.get("sample"), p.get("chrom"), p.get("start"), p.get("end"), p.get("log2")
    wt = p.get("weight")
    require(df, s, ch, st, en, lg, wt)
    df = df.copy()
    if not s:
        s = "sample"
        df[s] = "sample"
    for c in (st, en, lg):
        df[c] = numeric(df, c, summary)
    df = drop_na(df, [ch, st, en, lg], summary)
    df[ch] = df[ch].map(_norm_chrom)
    mode = p.get("input", "auto")
    if mode == "auto":
        per = df.groupby(s).size().median()
        med_len = (df[en] - df[st]).median()
        mode = "bins" if per > 2000 or med_len < 1e6 and per > 500 else "segments"
    summary["input"] = mode
    if mode == "bins":
        seg = _segments_from_bins(df, s, ch, st, en, lg, wt, p.get("min_bins", 5), p.get("alpha", 0.01), summary)
    else:
        seg = df[[s, ch, st, en, lg]].copy()
    gain, loss = float(p.get("gain", 0.2)), float(p.get("loss", -0.2))
    amp, ddel = float(p.get("amp", 0.8)), float(p.get("deep_del", -1.0))
    purity, ploidy = float(p.get("purity", 1.0)), float(p.get("ploidy", 2))

    def call(v):
        v = np.asarray(v, float)
        return np.select([v <= ddel, v <= loss, v >= amp, v >= gain], ["deep deletion", "loss", "amplification", "gain"],
                         "neutral")

    seg["copies"] = _copies(seg[lg].to_numpy(float), purity, ploidy).round(2)
    seg["call"] = call(seg[lg])
    seg["length_mb"] = ((seg[en] - seg[st]) / 1e6).round(3)
    seg = seg.sort_values([s, ch, st], key=lambda col: col.map(lambda v: _chrom_key(v)) if col.name == ch else col)
    seg = seg.rename(columns={s: "sample", ch: "chrom", st: "start", en: "end", lg: "log2"})
    s, ch, st, en, lg = "sample", "chrom", "start", "end", "log2"
    auto = ~seg[ch].isin(["X", "Y", "M", "MT"]) if p.get("exclude_sex_chromosomes", True) else np.ones(len(seg), bool)
    sa = seg[auto]
    tot = sa.groupby(s)["length_mb"].sum()
    alt = sa[sa["call"] != "neutral"].groupby(s)["length_mb"].sum().reindex(tot.index).fillna(0)
    per_sample = pd.DataFrame({"sample": tot.index, "fraction_genome_altered": (alt / tot).round(4).to_numpy(),
                               "segments": sa.groupby(s).size().reindex(tot.index).to_numpy()})
    res = {"main": seg, "samples": per_sample}
    n_samples = seg[s].nunique()
    # genome-wide frequency in 1 Mb bins
    freq_rows = []
    for c, g in sa.groupby(ch, sort=False):
        top = int(g[en].max())
        edges = np.arange(0, top + 1_000_000, 1_000_000)
        mids = edges[:-1] + 500_000
        gains = np.zeros(len(mids))
        losses = np.zeros(len(mids))
        amps = np.zeros(len(mids))
        dels = np.zeros(len(mids))
        covered = np.zeros(len(mids))
        for r in g.itertuples(index=False):
            i0, i1 = np.searchsorted(mids, getattr(r, st)), np.searchsorted(mids, getattr(r, en))
            if i1 <= i0:
                continue
            covered[i0:i1] += 1
            cl = r.call
            if cl in ("gain", "amplification"):
                gains[i0:i1] += 1
            if cl == "amplification":
                amps[i0:i1] += 1
            if cl in ("loss", "deep deletion"):
                losses[i0:i1] += 1
            if cl == "deep deletion":
                dels[i0:i1] += 1
        keep = covered > 0
        for m, gg, ll, aa, dd, cv in zip(mids[keep], gains[keep], losses[keep], amps[keep], dels[keep], covered[keep]):
            freq_rows.append({"chrom": c, "start": int(m - 500_000), "end": int(m + 500_000),
                              "pct_gain": round(100 * gg / cv, 2), "pct_loss": round(100 * ll / cv, 2),
                              "pct_amplified": round(100 * aa / cv, 2), "pct_deep_deletion": round(100 * dd / cv, 2),
                              "samples": int(cv)})
    freq = pd.DataFrame(freq_rows)
    if len(freq):
        freq = freq.sort_values(["chrom", "start"], key=lambda col: col.map(lambda v: _chrom_key(v)) if col.name == "chrom" else col)
        res["frequency"] = freq
    # genes
    genes = (tables or {}).get("genes")
    if genes is not None and len(genes):
        gcols = {c.lower(): c for c in genes.columns}
        gname = gcols.get("gene") or gcols.get("symbol") or gcols.get("name") or genes.columns[0]
        gch = gcols.get("chrom") or gcols.get("chromosome") or gcols.get("chr")
        gst, gen = gcols.get("start") or gcols.get("txstart"), gcols.get("end") or gcols.get("txend")
        if not (gch and gst and gen):
            raise AnalysisError(f"genes table needs gene, chrom, start, end columns; got {list(genes.columns)}")
        G = genes[[gname, gch, gst, gen]].copy()
        G.columns = ["gene", "chrom", "gstart", "gend"]
        G["chrom"] = G["chrom"].map(_norm_chrom)
        G = G[G["chrom"].isin(set(seg[ch]))]
        G = G.groupby("gene", as_index=False).agg(chrom=("chrom", "first"), gstart=("gstart", "min"), gend=("gend", "max"))
        want = as_list(p.get("genes"))
        if want:
            missing = [x for x in want if x not in set(G["gene"])]
            if missing:
                summary.setdefault("warnings", []).append(f"genes not in the gene table: {missing}")
            G = G[G["gene"].isin(want)]
        G["mid"] = ((G["gstart"] + G["gend"]) // 2).astype("int64")
        rows = []
        for c, gg in G.groupby("chrom"):
            sc_ = seg[seg[ch] == c]
            for sm, ss in sc_.groupby(s):
                ss = ss.sort_values(st)
                starts, ends = ss[st].to_numpy(), ss[en].to_numpy()
                idx = np.searchsorted(starts, gg["mid"].to_numpy(), side="right") - 1
                ok = (idx >= 0) & (gg["mid"].to_numpy() <= ends[np.clip(idx, 0, None)])
                if ok.any():
                    sub = ss.iloc[idx[ok]]
                    rows.append(pd.DataFrame({"sample": sm, "gene": gg["gene"].to_numpy()[ok], "chrom": c,
                                              "log2": sub[lg].to_numpy(), "copies": sub["copies"].to_numpy(),
                                              "call": sub["call"].to_numpy()}))
        if rows:
            gl = pd.concat(rows, ignore_index=True)
            gf = gl.groupby(["gene", "chrom"]).agg(
                samples=("sample", "nunique"),
                pct_gain=("call", lambda v: round(100 * np.isin(v, ["gain", "amplification"]).mean(), 2)),
                pct_amplified=("call", lambda v: round(100 * (v == "amplification").mean(), 2)),
                pct_loss=("call", lambda v: round(100 * np.isin(v, ["loss", "deep deletion"]).mean(), 2)),
                pct_deep_deletion=("call", lambda v: round(100 * (v == "deep deletion").mean(), 2)),
                median_log2=("log2", "median")).reset_index()
            gf = gf.merge(G[["gene", "gstart"]].rename(columns={"gstart": "start"}), on="gene", how="left")
            res["gene_frequency"] = gf.sort_values("pct_amplified", ascending=False)
            if G["gene"].nunique() <= 500:
                res["genes"] = gl
            else:
                summary.setdefault("notes", []).append(
                    "more than 500 genes: per-sample gene rows left out (use `genes` to pick some); gene_frequency "
                    "has every gene")
            focus = want[:20] if want else list(gf.sort_values("pct_amplified", ascending=False)["gene"].head(10))
            summary["genes"] = {r.gene: {"pct_amplified": r.pct_amplified, "pct_gain": r.pct_gain,
                                         "pct_loss": r.pct_loss, "pct_deep_deletion": r.pct_deep_deletion,
                                         "median_log2": rnd(r.median_log2, 3)}
                                for r in gf[gf["gene"].isin(focus)].itertuples()}
            if n_samples == 1 and want:
                one = gl.set_index("gene")
                summary["gene_calls"] = {g_: {"log2": rnd(one.loc[g_, "log2"], 3), "copies": rnd(one.loc[g_, "copies"], 3),
                                              "call": one.loc[g_, "call"]} for g_ in want if g_ in one.index}
    counts = seg["call"].value_counts()
    summary.update({
        "samples": int(n_samples), "segments": int(len(seg)),
        "segment_calls": {k: int(v) for k, v in counts.items()},
        "thresholds_log2": {"deep_deletion": ddel, "loss": loss, "gain": gain, "amplification": amp},
        "copies_formula": f"ploidy * 2^log2" + ("" if purity >= 0.999 else f", corrected for purity {purity}"),
        "median_fraction_genome_altered": rnd(per_sample["fraction_genome_altered"].median(), 4),
    })
    if len(freq):
        arm = freq
        summary["most_gained_regions"] = [f"chr{r.chrom}:{r.start // 1_000_000}-{r.end // 1_000_000} Mb ({r.pct_gain}%)"
                                          for r in arm.sort_values("pct_gain", ascending=False).head(5).itertuples()]
        summary["most_lost_regions"] = [f"chr{r.chrom}:{r.start // 1_000_000}-{r.end // 1_000_000} Mb ({r.pct_loss}%)"
                                        for r in arm.sort_values("pct_loss", ascending=False).head(5).itertuples()]
    if purity >= 0.999:
        summary.setdefault("notes", []).append(
            "copy numbers assume a pure, diploid tumour; with normal contamination the true change is larger than "
            "log2 suggests. Give purity (and ploidy) if known")
    return res, summary
