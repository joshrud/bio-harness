from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Enrichment dot plot of the top gene sets (e.g. results.<name> from the enrichment analysis): x = gene ratio "
    "or fold enrichment, dot size = overlap, colour = -log10 adjusted p."
)
PARAMS = {
    "term": "required: gene-set name column (e.g. set)",
    "p": "required: adjusted p column (e.g. padj)",
    "x": "x-axis column (default gene_ratio if present, else fold_enrichment)",
    "size": "size column (default overlap)",
    "top_n": "show this many most significant sets (default 15)",
    "title": "optional",
}


def plot(df, p, palette):
    term, pv = p["term"], p["p"]
    x = p.get("x") or ("gene_ratio" if "gene_ratio" in df.columns else "fold_enrichment")
    size = p.get("size") or ("overlap" if "overlap" in df.columns else None)
    require(df, term, pv, x, size)
    summary = {"template": "enrichment"}
    df = drop_na(df, [term, pv, x], summary).nsmallest(int(p.get("top_n", 15)), pv).iloc[::-1]
    lab = df[term].astype(str).str.replace("_", " ").str.slice(0, 55)
    fig, ax = plt.subplots(figsize=fig_size(6.5, 1.0 + 0.3 * len(df)))
    nl = -np.log10(df[pv].clip(lower=1e-300))
    sz = (df[size] / df[size].max() * 220 + 15) if size else 60
    sc = ax.scatter(df[x], np.arange(len(df)), s=sz, c=nl, cmap="viridis", edgecolors="0.3", linewidths=0.3)
    ax.set_yticks(range(len(df)))
    ax.set_yticklabels(lab, fontsize=8)
    ax.set_xlabel(p.get("xlabel") or x.replace("_", " "))
    fig.colorbar(sc, ax=ax, shrink=0.6, label=f"-log10 {pv}")
    if size:
        for v in np.unique(np.quantile(df[size], [0, 0.5, 1]).round()):
            ax.scatter([], [], s=v / df[size].max() * 220 + 15, c="0.5", label=str(int(v)))
        place_legend(ax, title=size)
    summary["sets"] = df[term].astype(str).tolist()[::-1]
    if p.get("title"):
        ax.set_title(p["title"])
    fig.tight_layout()
    return fig, summary
