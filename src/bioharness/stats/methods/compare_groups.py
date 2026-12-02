from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Compare a numeric value between groups: t-test / Welch / Mann-Whitney for two groups, ANOVA / Welch ANOVA / "
    "Kruskal-Wallis for more, paired t / Wilcoxon / Friedman with pair_id. 'auto' checks normality and variances "
    "and says which test it chose. Reports n, mean, SD, median per group, effect size, and Holm-adjusted pairwise "
    "comparisons. With `by`, runs separately for each level (e.g. per gene or per timepoint)."
)
PARAMS = {
    "value": "required: numeric column",
    "group": "required: column with the groups to compare",
    "test": "auto (default) | t | welch | mannwhitney | anova | welch_anova | kruskal | paired_t | wilcoxon | friedman",
    "pair_id": "optional: subject/donor column for paired or repeated-measures designs",
    "by": "optional: column (or list) to run the comparison separately within, e.g. gene or timepoint",
    "reference": "optional: control group; pairwise tests are then each-vs-reference instead of all pairs",
    "order": "optional: list giving group order",
    "alternative": "two-sided (default) | less | greater (two-group tests only)",
}
REQUIRES = ["scipy"]


def _desc(x):
    x = np.asarray(x, float)
    n = len(x)
    return {
        "n": n,
        "mean": rnd(np.mean(x)) if n else None,
        "sd": rnd(np.std(x, ddof=1)) if n > 1 else None,
        "median": rnd(np.median(x)) if n else None,
        "q1": rnd(np.percentile(x, 25)) if n else None,
        "q3": rnd(np.percentile(x, 75)) if n else None,
    }


def _hedges_g(a, b):
    na, nb = len(a), len(b)
    if na < 2 or nb < 2:
        return None
    sp = np.sqrt(((na - 1) * np.var(a, ddof=1) + (nb - 1) * np.var(b, ddof=1)) / (na + nb - 2))
    if sp == 0:
        return None
    d = (np.mean(a) - np.mean(b)) / sp
    return d * (1 - 3 / (4 * (na + nb) - 9))


def _normal(groups):
    """Shapiro-Wilk per group (n>=3). Returns (all_normal, details)."""
    det = {}
    ok = True
    for g, x in groups.items():
        if len(x) >= 3 and np.ptp(x) > 0:
            p = stats.shapiro(x).pvalue
            det[str(g)] = rnd(p, 3)
            ok = ok and p > 0.05
        else:
            det[str(g)] = None
    return ok, det


def _welch_anova(groups):
    xs = [np.asarray(x, float) for x in groups]
    k = len(xs)
    n = np.array([len(x) for x in xs], float)
    m = np.array([x.mean() for x in xs])
    v = np.array([x.var(ddof=1) for x in xs])
    w = n / v
    mw = (w * m).sum() / w.sum()
    a = (w * (m - mw) ** 2).sum() / (k - 1)
    tmp = ((1 - w / w.sum()) ** 2 / (n - 1)).sum()
    b = 1 + 2 * (k - 2) / (k ** 2 - 1) * tmp
    f = a / b
    df2 = (k ** 2 - 1) / (3 * tmp)
    return f, stats.f.sf(f, k - 1, df2), (k - 1, df2)


def _two(a, b, test, alt):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if test in ("t", "welch"):
        r = stats.ttest_ind(a, b, equal_var=(test == "t"), alternative=alt)
        ci = r.confidence_interval() if hasattr(r, "confidence_interval") else (np.nan, np.nan)
        return {"statistic": rnd(r.statistic), "p": float(r.pvalue), "diff": rnd(a.mean() - b.mean()),
                "ci_low": rnd(ci[0]), "ci_high": rnd(ci[1]), "effect_size": rnd(_hedges_g(a, b)),
                "effect_measure": "Hedges g"}
    if test == "mannwhitney":
        r = stats.mannwhitneyu(a, b, alternative=alt)
        rbc = 1 - 2 * r.statistic / (len(a) * len(b))
        return {"statistic": rnd(r.statistic), "p": float(r.pvalue), "diff": rnd(np.median(a) - np.median(b)),
                "effect_size": rnd(-rbc), "effect_measure": "rank-biserial r"}
    raise AnalysisError(f"Unknown two-group test {test}")


def _paired(a, b, test, alt):
    d = np.asarray(a, float) - np.asarray(b, float)
    if test == "paired_t":
        r = stats.ttest_rel(a, b, alternative=alt)
        ci = r.confidence_interval()
        dz = d.mean() / d.std(ddof=1) if len(d) > 1 and d.std(ddof=1) > 0 else None
        return {"statistic": rnd(r.statistic), "p": float(r.pvalue), "diff": rnd(d.mean()),
                "ci_low": rnd(ci[0]), "ci_high": rnd(ci[1]), "effect_size": rnd(dz), "effect_measure": "Cohen dz"}
    r = stats.wilcoxon(a, b, alternative=alt)
    return {"statistic": rnd(r.statistic), "p": float(r.pvalue), "diff": rnd(np.median(d)),
            "effect_measure": "median of differences"}


def _one(df, p, summary):
    val, grp, pid = p["value"], p["group"], p.get("pair_id")
    test = p.get("test", "auto")
    alt = p.get("alternative", "two-sided")
    levels = ordered(df[grp], p.get("order"))
    if len(levels) < 2:
        raise AnalysisError(f"Need at least 2 groups in '{grp}', found {levels}")
    groups = {g: df.loc[df[grp] == g, val].to_numpy(float) for g in levels}
    desc = [{"group": str(g), **_desc(x)} for g, x in groups.items()]
    paired = bool(pid)
    if paired:
        wide = df.pivot_table(index=pid, columns=grp, values=val, aggfunc="mean")
        complete = wide.dropna()
        if len(complete) < len(wide):
            summary.setdefault("warnings", []).append(
                f"{len(wide) - len(complete)} subjects lacked a value for every group and were left out of paired tests")
        wide = complete
    normal, sw = _normal(groups)
    equal_var = None
    if all(len(x) >= 2 for x in groups.values()):
        equal_var = stats.levene(*groups.values()).pvalue > 0.05
    k = len(levels)
    if test == "auto":
        small = min(len(x) for x in groups.values()) < 3
        if paired:
            test = ("paired_t" if normal else "wilcoxon") if k == 2 else "friedman"
        elif k == 2:
            test = "welch" if (normal and not small) else "mannwhitney"
        else:
            test = ("anova" if equal_var else "welch_anova") if (normal and not small) else "kruskal"
        reason = ("data looked normal (Shapiro p > 0.05 in each group)" if normal
                  else "at least one group did not look normal (Shapiro p <= 0.05) or n < 3")
        summary.setdefault("choices", []).append(f"test '{test}' chosen automatically: {reason}")
    parametric = test in ("t", "welch", "anova", "welch_anova", "paired_t")
    omnibus = None
    if k > 2 or test in ("anova", "welch_anova", "kruskal", "friedman"):
        if test == "anova":
            r = stats.f_oneway(*groups.values())
            omnibus = {"test": "one-way ANOVA", "statistic": rnd(r.statistic), "p": float(r.pvalue)}
        elif test == "welch_anova":
            f, pv, dfs = _welch_anova(groups.values())
            omnibus = {"test": "Welch ANOVA", "statistic": rnd(f), "p": float(pv), "df": [rnd(d, 4) for d in dfs]}
        elif test == "kruskal":
            r = stats.kruskal(*groups.values())
            omnibus = {"test": "Kruskal-Wallis", "statistic": rnd(r.statistic), "p": float(r.pvalue)}
        elif test == "friedman":
            if not paired:
                raise AnalysisError("friedman needs pair_id (the subject column)")
            r = stats.friedmanchisquare(*[wide[g].to_numpy() for g in levels if g in wide])
            omnibus = {"test": "Friedman", "statistic": rnd(r.statistic), "p": float(r.pvalue)}
        elif test in ("t", "welch", "mannwhitney", "paired_t", "wilcoxon"):
            pass
        else:
            raise AnalysisError(f"Unknown test '{test}'")
    # pairwise
    ref = p.get("reference")
    if ref is not None and ref not in levels:
        raise AnalysisError(f"reference '{ref}' is not one of the groups {levels}")
    pairs = [(g, ref) for g in levels if g != ref] if ref is not None else [
        (levels[i], levels[j]) for i in range(k) for j in range(i + 1, k)]
    if k == 2 and ref is None:
        pairs = [(levels[1], levels[0])]
    if paired:
        pt = "paired_t" if parametric else "wilcoxon"
    else:
        pt = ("t" if test == "t" or (test == "anova" and k > 2) else "welch") if parametric else "mannwhitney"
    rows = []
    for a, b in pairs:
        if paired:
            if a not in wide or b not in wide or len(wide) < 2:
                continue
            res = _paired(wide[a], wide[b], pt, alt)
            na = nb = len(wide)
        else:
            xa, xb = groups[a], groups[b]
            if len(xa) < 2 or len(xb) < 2:
                summary.setdefault("warnings", []).append(f"{a} vs {b}: a group has n < 2, no test")
                continue
            res = _two(xa, xb, pt, alt)
            na, nb = len(xa), len(xb)
        rows.append({"group1": str(a), "group2": str(b), "n1": na, "n2": nb, "test": pt, **res})
    out = pd.DataFrame(rows)
    if len(out):
        out["p_adj"] = holm(out["p"]) if len(out) > 1 else out["p"]
        out["p_adj_method"] = "holm" if len(out) > 1 else "none"
    extra = {"descriptives": desc, "normality_shapiro_p": sw,
             "equal_variance_levene": None if equal_var is None else bool(equal_var)}
    if omnibus:
        extra["omnibus"] = omnibus
    return out, desc, extra


def run(df, p, tables=None):
    summary = {"analysis": "compare_groups"}
    require(df, p.get("value"), p.get("group"), p.get("pair_id"), *as_list(p.get("by")))
    df = df.copy()
    df[p["value"]] = numeric(df, p["value"], summary)
    by = as_list(p.get("by"))
    df = drop_na(df, [p["value"], p["group"], *by], summary)
    if not by:
        out, desc, extra = _one(df, p, summary)
        summary.update(extra)
        return {"main": out, "descriptives": pd.DataFrame(desc)}, summary
    outs, descs, omni = [], [], []
    for key, sub in df.groupby(by, sort=True):
        key = key if isinstance(key, tuple) else (key,)
        tag = dict(zip(by, key))
        try:
            o, d, extra = _one(sub, p, summary)
        except AnalysisError as e:
            summary.setdefault("warnings", []).append(f"{tag}: {e}")
            continue
        outs.append(o.assign(**tag))
        descs.append(pd.DataFrame(d).assign(**tag))
        if "omnibus" in extra:
            omni.append({**tag, **extra["omnibus"]})
    out = pd.concat(outs, ignore_index=True) if outs else pd.DataFrame()
    if len(out) and len(outs) > 1:
        out["p_adj_across_by_bh"] = bh(out["p"])
        summary.setdefault("notes", []).append(
            f"{len(outs)} separate comparisons by {by}; p_adj_across_by_bh corrects across all of them (BH)")
    summary["groups_tested"] = len(outs)
    res = {"main": out, "descriptives": pd.concat(descs, ignore_index=True) if descs else None}
    if omni:
        o = pd.DataFrame(omni)
        o["p_adj_bh"] = bh(o["p"])
        res["omnibus"] = o
    return res, summary
