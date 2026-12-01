from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = "Volcano plot of differential-expression results: log2 fold change vs -log10 p, significant hits coloured and the top hits labelled."
PARAMS = {
    "fc": "required: log2 fold-change column",
    "p": "required: p-value column (use the adjusted p / FDR column if there is one)",
    "label": "optional: column with feature names (e.g. gene)",
    "fc_threshold": "absolute log2FC cut-off (default 1)",
    "p_threshold": "p cut-off (default 0.05)",
    "top_n": "label this many most significant hits (default 10)",
    "title / xlabel / ylabel": "optional labels",
}


def plot(df, p, palette):
    fc, pv, lab = p["fc"], p["p"], p.get("label")
    require(df, fc, pv, lab)
    summary = {"template": "volcano"}
    df = drop_na(df, [fc, pv], summary).copy()
    fct, pt = float(p.get("fc_threshold", 1.0)), float(p.get("p_threshold", 0.05))
    floor = df.loc[df[pv] > 0, pv].min() if (df[pv] > 0).any() else 1e-300
    if (df[pv] <= 0).any():
        summary.setdefault("warnings", []).append(f"{int((df[pv] <= 0).sum())} p-values of 0 drawn at the smallest non-zero p")
    df["_nlp"] = -np.log10(df[pv].clip(lower=floor))
    up = (df[fc] >= fct) & (df[pv] < pt)
    down = (df[fc] <= -fct) & (df[pv] < pt)
    df["_cls"] = np.where(up, "up", np.where(down, "down", "ns"))
    summary.update({"up": int(up.sum()), "down": int(down.sum()), "total": len(df), "fc_threshold": fct, "p_threshold": pt})
    colors = {"up": "#D55E00", "down": "#0072B2", "ns": "0.75"}
    fig, ax = plt.subplots(figsize=(5.5, 5))
    for cls in ["ns", "down", "up"]:
        d = df[df["_cls"] == cls]
        ax.scatter(d[fc], d["_nlp"], s=10 if cls == "ns" else 16, c=colors[cls], alpha=0.8, edgecolors="none",
                   label=f"{cls} ({len(d)})", rasterized=len(d) > 5000)
    ax.axvline(fct, ls="--", lw=0.7, c="0.4")
    ax.axvline(-fct, ls="--", lw=0.7, c="0.4")
    ax.axhline(-np.log10(pt), ls="--", lw=0.7, c="0.4")
    if lab:
        top = df[df["_cls"] != "ns"].nsmallest(int(p.get("top_n", 10)), pv)
        summary["labelled"] = top[lab].astype(str).tolist()
        for _, r in top.iterrows():
            ax.annotate(str(r[lab]), (r[fc], r["_nlp"]), fontsize=7, xytext=(3, 2), textcoords="offset points")
    ax.set_xlabel(p.get("xlabel") or f"log2 fold change ({fc})")
    ax.set_ylabel(p.get("ylabel") or f"-log10 {pv}")
    ax.legend(frameon=False, loc="upper left", fontsize=8)
    p = {**p, "xlabel": None, "ylabel": None}
    return finish(fig, ax, p, summary)
