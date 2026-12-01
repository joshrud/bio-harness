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
    "hue_order": "optional: list giving the order of hue groups (legend and colours), e.g. [\"untreated\", \"treated\"]",
    "style": "optional: sample-level column for marker shape (e.g. batch)",
    "scale": "scale features to unit variance (default true)",
    "top_variable": "use only the N most variable features (default all)",
    "components": "which two PCs to plot, e.g. [1, 3] (default [1, 2])",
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
    i, j = [int(k) - 1 for k in p.get("components", [1, 2])]
    if max(i, j) >= len(S):
        raise SystemExit(f"Only {len(S)} components available.")
    a, b = f"PC{i + 1}", f"PC{j + 1}"
    pcs = pd.DataFrame({a: U[:, i] * S[i], b: U[:, j] * S[j]}, index=m.index)
    meta_cols = [c for c in (hue, sty) if c]
    if meta_cols:
        meta = df.drop_duplicates(s).set_index(s)[meta_cols]
        pcs = pcs.join(meta)
    summary.update({"samples": int(m.shape[0]), "features": int(m.shape[1]), "variance_explained": [round(float(x), 4) for x in var[:5]]})
    fig, ax = plt.subplots(figsize=fig_size(5.5, 4.8))
    data = pcs.reset_index()
    kw = dict(data=data, x=a, y=b, ax=ax, s=point_area(60), alpha=point_alpha(1.0), edgecolor="white", linewidth=0.5)
    if hue:
        data[hue] = data[hue].astype(str)
        levels = ordered(data[hue], p.get("hue_order"))
        kw.update(hue=hue, hue_order=levels, palette=colors_for(levels))
    else:
        kw.update(color=colors_for(["samples"])[0])
    if sty:
        kw.update(style=sty)
    sns.scatterplot(**kw)
    ax.set_xlabel(f"{a} ({var[i]:.1%})")
    ax.set_ylabel(f"{b} ({var[j]:.1%})")
    if hue or sty:
        place_legend(ax)
    if p.get("label"):
        ax.margins(x=0.18, y=0.1)  # room so labels near the edge stay inside the axes, clear of the legend
        label_points(ax, pcs[a], pcs[b], pcs.index)
    return finish(fig, ax, p, summary)
