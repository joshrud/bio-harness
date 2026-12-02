from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Manhattan plot of association results (GWAS, EWAS, QTL, burden tests): -log10 p along the genome, "
    "chromosomes in alternating colours, genome-wide (5e-8) and suggestive (1e-5) lines, top hits labelled."
)
PARAMS = {
    "chrom": "required: chromosome column (1-22, X, Y, MT; 'chr' prefix ok)",
    "pos": "required: base-pair position column",
    "p": "required: p-value column",
    "label": "optional: SNP/gene name column for labelling top hits",
    "top_n": "label this many independent top hits (default 10, one per 1 Mb window)",
    "genomewide": "significance line (default 5e-8)",
    "suggestive": "suggestive line (default 1e-5; null to hide)",
    "title": "optional",
}

CHR_ORDER = [str(i) for i in range(1, 23)] + ["X", "Y", "XY", "MT", "M"]


def plot(df, p, palette):
    ch, pos, pv = p["chrom"], p["pos"], p["p"]
    require(df, ch, pos, pv, p.get("label"))
    summary = {"template": "manhattan"}
    df = drop_na(df, [ch, pos, pv], summary).copy()
    df["_c"] = df[ch].astype(str).str.replace("^chr", "", regex=True, case=False)
    known = [c for c in CHR_ORDER if c in set(df["_c"])]
    other = sorted(set(df["_c"]) - set(known))
    order = known + other
    df["_ci"] = df["_c"].map({c: i for i, c in enumerate(order)})
    df = df.sort_values(["_ci", pos])
    pmin = df.loc[df[pv] > 0, pv].min()
    df["_y"] = -np.log10(df[pv].clip(lower=pmin if pd.notna(pmin) else 1e-300))
    offs, ticks, off = {}, [], 0
    for c in order:
        mx = df.loc[df["_c"] == c, pos].max()
        offs[c] = off
        ticks.append(off + mx / 2)
        off += mx + 1
    df["_x"] = df[pos] + df["_c"].map(offs)
    fig, ax = plt.subplots(figsize=fig_size(10, 4))
    cols = [palette[0], "#7fa6c9"] if p.get("alternate_colors") is None else p["alternate_colors"]
    for i, c in enumerate(order):
        d = df[df["_c"] == c]
        ax.scatter(d["_x"], d["_y"], s=point_area(4), c=cols[i % 2], lw=0, rasterized=len(df) > 20000)
    gw = float(p.get("genomewide", 5e-8))
    ax.axhline(-np.log10(gw), color="#D55E00", lw=0.8, ls="--")
    if p.get("suggestive", 1e-5):
        ax.axhline(-np.log10(float(p.get("suggestive", 1e-5))), color="0.5", lw=0.6, ls=":")
    ax.set_xticks(ticks)
    ax.set_xticklabels(order, fontsize=7)
    ax.set_xlim(df["_x"].min() - off * 0.005, df["_x"].max() + off * 0.005)
    ax.set_xlabel(p.get("xlabel") or "Chromosome")
    ax.set_ylabel(p.get("ylabel") or "-log10(p)")
    hits = df[df[pv] < gw].sort_values(pv)
    lead = []
    for _, r in hits.iterrows():
        if all(r["_c"] != q["_c"] or abs(r[pos] - q[pos]) > 1e6 for q in lead):
            lead.append(r)
        if len(lead) >= int(p.get("top_n", 10)):
            break
    if p.get("label"):
        if lead:
            label_points(ax, np.array([r["_x"] for r in lead]), np.array([r["_y"] for r in lead]),
                         [str(r[p["label"]]) for r in lead], fontsize=7)
    summary.update({"variants": int(len(df)), "genomewide_significant": int((df[pv] < gw).sum()),
                    "independent_loci_1mb": len(lead),
                    "lead": [{"chrom": r["_c"], "pos": int(r[pos]), "p": float(r[pv]),
                              **({"label": str(r[p['label']])} if p.get("label") else {})} for r in lead]})
    chi = None
    try:
        from scipy import stats

        chi = float(np.median(stats.chi2.isf(df[pv].clip(1e-300, 1), 1)) / stats.chi2.ppf(0.5, 1))
        summary["lambda_gc"] = round(chi, 3)
    except Exception:
        pass
    return finish(fig, ax, {"title": p.get("title")}, summary)
