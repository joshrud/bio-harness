from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Diagnostic/biomarker performance: ROC curve, AUC with a bootstrap 95% CI, the Youden-optimal cut-off and the "
    "sensitivity, specificity, PPV and NPV there (or at a cut-off you give). With `marker` in long format, "
    "evaluates many markers at once. Returns the curve for plotting."
)
PARAMS = {
    "score": "required: numeric biomarker / predicted-probability column",
    "outcome": "required: true class column (binary)",
    "positive": "value of outcome that counts as positive (default: 1/True/'yes'/the second sorted level)",
    "marker": "optional: column naming the marker (long format, one ROC per marker)",
    "cutoff": "optional: evaluate at this cut-off instead of Youden's",
    "n_boot": "bootstrap resamples for the AUC CI (default 1000)",
}
REQUIRES = ["scipy"]


def _auc(y, s):
    r = stats.rankdata(s)
    npos = y.sum()
    nneg = len(y) - npos
    return (r[y == 1].sum() - npos * (npos + 1) / 2) / (npos * nneg)


def _curve(y, s):
    thr = np.unique(s)[::-1]
    P, N = y.sum(), len(y) - y.sum()
    tpr = [0.0] + [((s >= t) & (y == 1)).sum() / P for t in thr]
    fpr = [0.0] + [((s >= t) & (y == 0)).sum() / N for t in thr]
    return np.array(fpr), np.array(tpr), np.concatenate([[np.inf], thr])


def _at(y, s, c):
    pred = s >= c
    tp, fp = int((pred & (y == 1)).sum()), int((pred & (y == 0)).sum())
    fn, tn = int((~pred & (y == 1)).sum()), int((~pred & (y == 0)).sum())
    div = lambda a, b: rnd(a / b, 4) if b else None  # noqa: E731
    return {"cutoff": rnd(c), "sensitivity": div(tp, tp + fn), "specificity": div(tn, tn + fp),
            "ppv": div(tp, tp + fp), "npv": div(tn, tn + fn), "tp": tp, "fp": fp, "fn": fn, "tn": tn}


def run(df, p, tables=None):
    summary = {"analysis": "roc"}
    sc, oc, mk = p.get("score"), p.get("outcome"), p.get("marker")
    require(df, sc, oc, mk)
    df = df.copy()
    df[sc] = numeric(df, sc, summary)
    df = drop_na(df, [sc, oc, mk], summary)
    pos = p.get("positive")
    if pos is None:
        lv = ordered(df[oc])
        cand = [v for v in lv if str(v).lower() in ("1", "true", "yes", "positive", "responder", "case", "1.0")]
        pos = cand[0] if cand else lv[-1]
        summary.setdefault("choices", []).append(f"positive class = {pos!r}")
    rng = np.random.default_rng(0)
    rows, curves = [], []
    for key, sub in (df.groupby(mk, sort=True) if mk else [("score", df)]):
        y = (sub[oc].astype(str) == str(pos)).to_numpy().astype(int)
        s = sub[sc].to_numpy(float)
        if y.sum() == 0 or y.sum() == len(y):
            summary.setdefault("warnings", []).append(f"{key}: only one class present, no ROC")
            continue
        auc = _auc(y, s)
        direction = "higher = positive"
        if auc < 0.5:
            s, auc, direction = -s, 1 - auc, "lower = positive"
        boots = []
        for _ in range(int(p.get("n_boot", 1000))):
            i = rng.integers(0, len(y), len(y))
            if 0 < y[i].sum() < len(i):
                boots.append(_auc(y[i], s[i]))
        fpr, tpr, thr = _curve(y, s)
        if p.get("cutoff") is not None:
            c = float(p["cutoff"]) * (-1 if direction.startswith("lower") else 1)
        else:
            j = np.argmax(tpr - fpr)
            c = thr[j] if np.isfinite(thr[j]) else thr[1]
        at = _at(y, s, c)
        if direction.startswith("lower"):
            at["cutoff"] = rnd(-c)
        rows.append({"marker": str(key), "n_pos": int(y.sum()), "n_neg": int(len(y) - y.sum()), "auc": rnd(auc, 4),
                     "auc_ci_low": rnd(np.percentile(boots, 2.5), 4) if boots else None,
                     "auc_ci_high": rnd(np.percentile(boots, 97.5), 4) if boots else None,
                     "direction": direction,
                     "cutoff_rule": "given" if p.get("cutoff") is not None else "Youden J", **at})
        sign = -1 if direction.startswith("lower") else 1
        curves.append(pd.DataFrame({"marker": str(key), "fpr": fpr, "tpr": tpr, "threshold": sign * thr}))
    out = pd.DataFrame(rows)
    summary["results"] = rows[:20]
    return {"main": out, "curve": pd.concat(curves, ignore_index=True) if curves else None}, summary
