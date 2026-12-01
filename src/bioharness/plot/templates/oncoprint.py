from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Oncoprint: genes x samples grid of alterations (mutation types, CNAs, fusions) with genes ordered by "
    "frequency, samples sorted to show mutual exclusivity, % altered per gene on the right and alterations per "
    "sample on top. Long input: one row per sample x gene x alteration (e.g. a MAF or VCF genotype table)."
)
PARAMS = {
    "sample": "required: sample column (e.g. Tumor_Sample_Barcode)",
    "gene": "required: gene column (e.g. Hugo_Symbol)",
    "alteration": "optional: alteration type column (e.g. Variant_Classification); default 'altered'",
    "top_n": "genes to show (default 20, most frequently altered)",
    "all_samples": "optional: list of all sample ids, so unaltered samples are counted",
    "title": "optional",
}


def plot(df, p, palette):
    s, g, a = p["sample"], p["gene"], p.get("alteration")
    require(df, s, g, a)
    summary = {"template": "oncoprint"}
    df = drop_na(df, [s, g], summary).copy()
    df["_a"] = df[a].astype(str).str.replace("_", " ") if a else "altered"
    samples = list(dict.fromkeys(list(p.get("all_samples") or []) + list(pd.unique(df[s]))))
    freq = df.groupby(g)[s].nunique().sort_values(ascending=False)
    genes = list(freq.index[: int(p.get("top_n", 20))])
    df = df[df[g].isin(genes)]
    kinds = list(df["_a"].value_counts().index)
    cmap = dict(zip(kinds, colors_for(kinds, list(palette) + [matplotlib.colors.to_hex(plt.cm.tab10(i)) for i in range(10)])))
    first = df.groupby([s, g])["_a"].agg(lambda x: x.value_counts().index[0] if x.nunique() == 1 else "Multi hit")
    if (first == "Multi hit").any():
        cmap["Multi hit"] = "#000000"
    M = pd.DataFrame(0, index=genes, columns=samples)
    for (ss, gg) in first.index:
        M.loc[gg, ss] = 1
    order = sorted(samples, key=lambda c: tuple(-M[c].to_numpy()))
    n_s, n_g = len(order), len(genes)
    fig = plt.figure(figsize=fig_size(min(14, 2.5 + 0.12 * n_s), 1.5 + 0.28 * n_g))
    gs = fig.add_gridspec(2, 2, height_ratios=[1, max(3, n_g * 0.5)], width_ratios=[8, 1.2], hspace=0.05, wspace=0.03)
    ax = fig.add_subplot(gs[1, 0])
    top = fig.add_subplot(gs[0, 0], sharex=ax)
    right = fig.add_subplot(gs[1, 1], sharey=ax)
    ax.add_patch(plt.Rectangle((-0.5, -0.5), n_s, n_g, color="0.93", zorder=0))
    xi = {c: i for i, c in enumerate(order)}
    yi = {gg: i for i, gg in enumerate(genes)}
    for (ss, gg), kind in first.items():
        ax.add_patch(plt.Rectangle((xi[ss] - 0.42, yi[gg] - 0.38), 0.84, 0.76, color=cmap[kind], lw=0))
    ax.set_xlim(-0.5, n_s - 0.5)
    ax.set_ylim(n_g - 0.5, -0.5)
    ax.set_yticks(range(n_g))
    ax.set_yticklabels(genes, fontsize=8, style="italic")
    ax.set_xticks([] if n_s > 40 else range(n_s))
    if n_s <= 40:
        ax.set_xticklabels(order, rotation=90, fontsize=6)
    per_s = first.reset_index().groupby(s).size().reindex(order).fillna(0)
    top.bar(range(n_s), per_s.to_numpy(), color="0.5", width=0.85)
    top.axis("off")
    pct = (M.sum(axis=1) / max(n_s, 1) * 100).reindex(genes)
    right.barh(range(n_g), pct.to_numpy(), color="0.5", height=0.7)
    for i, v in enumerate(pct):
        right.text(v + 1, i, f"{v:.0f}%", va="center", fontsize=7)
    right.axis("off")
    for sp in ax.spines.values():
        sp.set_visible(False)
    from matplotlib.patches import Patch

    hs = [Patch(color=c, label=k) for k, c in cmap.items()]
    ax.legend(handles=hs, loc="upper center", bbox_to_anchor=(0.5, -0.02 if n_s > 40 else -0.25), ncol=min(4, len(hs)),
              frameon=False, fontsize=7)
    summary.update({"samples": n_s, "genes": genes, "pct_altered": {k: round(float(v), 1) for k, v in pct.items()}})
    if p.get("title"):
        top.set_title(p["title"])
    return fig, summary
