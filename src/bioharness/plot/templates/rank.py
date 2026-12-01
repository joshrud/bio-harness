from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Rank plot: every feature's score sorted (e.g. CRISPR gene log fold change or MAGeCK score, protein "
    "abundance, DepMap effect), with the extreme hits and any named genes highlighted and labelled."
)
PARAMS = {
    "value": "required: score column",
    "label": "required: feature name column",
    "top_n": "label this many at each end (default 10)",
    "highlight": "optional list of feature names to always mark",
    "ascending": "rank from most negative (default true; depletion screens)",
    "title / ylabel": "optional",
}


def plot(df, p, palette):
    v, lab = p["value"], p["label"]
    require(df, v, lab)
    summary = {"template": "rank"}
    df = drop_na(df, [v, lab], summary).sort_values(v, ascending=bool(p.get("ascending", True))).reset_index(drop=True)
    df["_r"] = np.arange(1, len(df) + 1)
    fig, ax = plt.subplots(figsize=fig_size(6, 4.2))
    ax.scatter(df["_r"], df[v], s=point_area(6), c="0.7", lw=0, rasterized=len(df) > 5000)
    k = int(p.get("top_n", 10))
    lo, hi = df.head(k), df.tail(k)
    ax.scatter(lo["_r"], lo[v], s=point_area(18), c=color("down", "#0072B2"), lw=0)
    ax.scatter(hi["_r"], hi[v], s=point_area(18), c=color("up", "#D55E00"), lw=0)
    hl = df[df[lab].astype(str).isin([str(x) for x in (p.get("highlight") or [])])]
    ax.scatter(hl["_r"], hl[v], s=point_area(30), facecolors="none", edgecolors="k", lw=1)
    lab_df = pd.concat([lo, hi, hl]).drop_duplicates(lab)
    label_points(ax, lab_df["_r"].to_numpy(), lab_df[v].to_numpy(), lab_df[lab].astype(str).tolist(), fontsize=7)
    ax.axhline(0, color="0.4", lw=0.6)
    ax.set_xlabel(p.get("xlabel") or "Rank")
    ax.set_ylabel(p.get("ylabel") or v)
    summary.update({"n": int(len(df)), "bottom": lo[lab].astype(str).tolist(), "top": hi[lab].astype(str).tolist()[::-1]})
    return finish(fig, ax, {"title": p.get("title")}, summary)
