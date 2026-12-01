from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "ROC curve(s) for one or more biomarkers or models, AUC in the legend, diagonal reference, and the "
    "Youden-optimal point marked. One row per subject with a score and the true outcome."
)
PARAMS = {
    "score": "required: numeric score column",
    "outcome": "required: true class column (binary)",
    "positive": "value of outcome that counts as positive (default 1/True/yes or the second sorted level)",
    "marker": "optional: column naming the marker (long format, one curve per marker)",
    "title": "optional",
}


def _roc(y, s):
    thr = np.unique(s)[::-1]
    P, N = y.sum(), len(y) - y.sum()
    tpr = np.array([0.0] + [((s >= t) & (y == 1)).sum() / P for t in thr])
    fpr = np.array([0.0] + [((s >= t) & (y == 0)).sum() / N for t in thr])
    return fpr, tpr


def plot(df, p, palette):
    from scipy import stats

    sc, oc, mk = p["score"], p["outcome"], p.get("marker")
    require(df, sc, oc, mk)
    summary = {"template": "roc"}
    df = drop_na(df, [sc, oc, mk], summary)
    pos = p.get("positive")
    if pos is None:
        lv = ordered(df[oc])
        cand = [v for v in lv if str(v).lower() in ("1", "true", "yes", "positive", "responder", "case")]
        pos = cand[0] if cand else lv[-1]
    summary["positive_class"] = str(pos)
    markers = ordered(df[mk]) if mk else [sc]
    fig, ax = plt.subplots(figsize=fig_size(4.8, 4.8))
    aucs = {}
    for m, c in zip(markers, colors_for(markers, palette)):
        sub = df if not mk else df[df[mk] == m]
        y = (sub[oc].astype(str) == str(pos)).to_numpy().astype(int)
        s = pd.to_numeric(sub[sc], errors="coerce").to_numpy(float)
        if y.sum() in (0, len(y)):
            continue
        r = stats.rankdata(s)
        auc = (r[y == 1].sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (len(y) - y.sum()))
        flip = auc < 0.5
        if flip:
            s, auc = -s, 1 - auc
        fpr, tpr = _roc(y, s)
        ax.step(fpr, tpr, where="post", color=c, lw=1.8, label=f"{m}: AUC {auc:.3f}" + (" (lower = positive)" if flip else ""))
        j = np.argmax(tpr - fpr)
        ax.plot(fpr[j], tpr[j], "o", color=c, ms=6, mfc="white")
        aucs[str(m)] = round(float(auc), 4)
        summary.setdefault("n", {})[str(m)] = {"positive": int(y.sum()), "negative": int(len(y) - y.sum())}
    ax.plot([0, 1], [0, 1], color="0.6", lw=0.8, ls="--")
    ax.set_xlim(-0.01, 1.01)
    ax.set_ylim(-0.01, 1.01)
    ax.set_xlabel(p.get("xlabel") or "1 - specificity (false positive rate)")
    ax.set_ylabel(p.get("ylabel") or "Sensitivity (true positive rate)")
    place_legend(ax, default="lower right")
    summary["auc"] = aucs
    if p.get("title"):
        ax.set_title(p["title"])
    fig.tight_layout()
    return fig, summary
