from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "PCA of samples from long data (sample, feature, value), e.g. expression per sample and gene. "
    "Features are centred (and optionally scaled); points are coloured by a sample-level column."
)
PARAMS = {
    "sample": "required: column identifying samples (points)",
    "feature": "required: column identifying features (e.g. gene)",
    "value": "required: numeric column",
    "hue": "optional: sample-level column to colour by (e.g. treatment)",
    "style": "optional: sample-level column for marker shape (e.g. batch)",
    "scale": "scale features to unit variance (default true)",
    "top_variable": "use only the N most variable features (default all)",
    "label": "label points with sample ids (default false)",
    "title": "optional title",
}


def plot(df, p, palette):
    s, f, v, hue, sty = p["sample"], p["feature"], p["value"], p.get("hue"), p.get("style")
    require(df, s, f, v, hue, sty)
    summary = {"template": "pca"}
    df = drop_na(df, [s, f, v], summary)
    m = df.pivot_table(index=s, columns=f, values=v, aggfunc="mean")
    m = m.dropna(axis=1)
    if p.get("top_variable"):
        m = m[m.var().sort_values(ascending=False).index[: int(p["top_variable"])]]
    m = m.loc[:, m.var() > 0]
    if m.shape[0] < 3 or m.shape[1] < 2:
        raise SystemExit(f"Need at least 3 samples and 2 varying features for PCA, got {m.shape}.")
    X = m.values - m.values.mean(axis=0)
    if p.get("scale", True):
        X = X / m.values.std(axis=0, ddof=1)
    U, S, Vt = np.linalg.svd(X, full_matrices=False)
    var = S**2 / (S**2).sum()
    pcs = pd.DataFrame(U[:, :2] * S[:2], index=m.index, columns=["PC1", "PC2"])
    meta_cols = [c for c in (hue, sty) if c]
    if meta_cols:
        meta = df.drop_duplicates(s).set_index(s)[meta_cols]
        pcs = pcs.join(meta)
    summary.update({"samples": int(m.shape[0]), "features": int(m.shape[1]), "variance_explained": [round(float(x), 4) for x in var[:5]]})
    fig, ax = plt.subplots(figsize=(5.5, 4.8))
    kw = dict(data=pcs.reset_index(), x="PC1", y="PC2", ax=ax, s=60, edgecolor="white", linewidth=0.5)
    if hue:
        levels = ordered(pcs[hue].astype(str))
        kw["data"][hue] = kw["data"][hue].astype(str)
        kw.update(hue=hue, hue_order=levels, palette=palette[: len(levels)])
    else:
        kw.update(color=palette[0])
    if sty:
        kw.update(style=sty)
    sns.scatterplot(**kw)
    if p.get("label"):
        for idx, r in pcs.iterrows():
            ax.annotate(str(idx), (r["PC1"], r["PC2"]), fontsize=7, xytext=(3, 3), textcoords="offset points")
    ax.set_xlabel(f"PC1 ({var[0]:.1%})")
    ax.set_ylabel(f"PC2 ({var[1]:.1%})")
    if hue or sty:
        ax.legend(frameon=False, bbox_to_anchor=(1.01, 1), loc="upper left")
    return finish(fig, ax, p, summary)
