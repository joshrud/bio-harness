from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Regression model from an R-style formula (statsmodels): linear (OLS), logistic, Poisson, negative binomial, "
    "or a linear mixed model with random intercepts (e.g. repeated measures per patient). Returns one row per "
    "term with estimate, SE, 95% CI and p; odds ratios (logistic) or rate ratios (Poisson/NB) as exp(estimate). "
    "Use it for adjusted comparisons, ANCOVA (change ~ baseline + arm), interactions and trends."
)
PARAMS = {
    "formula": "required: e.g. 'response ~ C(arm) + age + sex' or 'log2_value ~ treatment * timepoint'. "
               "Wrap categorical numbers in C(); Q('name with spaces') for awkward column names; np.log(x) allowed",
    "family": "ols (default) | logistic | poisson | negbin | mixed",
    "groups": "mixed only: column with the grouping factor (e.g. subject_id) for random intercepts",
    "reference": "optional dict {column: reference level} for categorical variables",
}
REQUIRES = ["statsmodels", "scipy"]


def run(df, p, tables=None):
    import statsmodels.api as sm
    import statsmodels.formula.api as smf

    summary = {"analysis": "regression"}
    formula = p.get("formula")
    if not formula or "~" not in formula:
        raise AnalysisError("Give a formula like 'y ~ x1 + C(group)'.")
    fam = p.get("family", "ols")
    for col, lvl in (p.get("reference") or {}).items():
        require(df, col)
        levels = [lvl] + [v for v in ordered(df[col]) if v != lvl]
        df[col] = pd.Categorical(df[col], categories=levels)
    if fam == "mixed":
        require(df, p.get("groups"))
    try:
        if fam == "ols":
            m = smf.ols(formula, df).fit()
        elif fam == "logistic":
            lhs = formula.split("~")[0].strip()
            if lhs in df.columns and (pd.api.types.is_object_dtype(df[lhs]) or pd.api.types.is_string_dtype(df[lhs])):
                raise AnalysisError(f"'{lhs}' is text; make it 0/1 in SQL (e.g. CASE WHEN ... THEN 1 ELSE 0 END)")
            m = smf.logit(formula, df).fit(disp=0)
        elif fam == "poisson":
            m = smf.glm(formula, df, family=sm.families.Poisson()).fit()
        elif fam == "negbin":
            m = smf.negativebinomial(formula, df).fit(disp=0)
        elif fam == "mixed":
            m = smf.mixedlm(formula, df, groups=df[p["groups"]]).fit()
        else:
            raise AnalysisError(f"Unknown family '{fam}'")
    except AnalysisError:
        raise
    except Exception as e:  # patsy / convergence errors: hand back readable text
        raise AnalysisError(f"Model failed: {type(e).__name__}: {e}")
    ci = m.conf_int()
    out = pd.DataFrame({
        "term": [str(t) for t in m.params.index],
        "estimate": m.params.values,
        "se": m.bse.values,
        "ci_low": ci.iloc[:, 0].values,
        "ci_high": ci.iloc[:, 1].values,
        "p": m.pvalues.values,
    })
    if fam in ("logistic", "poisson", "negbin"):
        lab = "odds_ratio" if fam == "logistic" else "rate_ratio"
        out[lab] = np.exp(out["estimate"])
        out[f"{lab}_ci_low"] = np.exp(out["ci_low"])
        out[f"{lab}_ci_high"] = np.exp(out["ci_high"])
    summary.update({"family": fam, "formula": formula, "n": int(m.nobs)})
    for k, attr in [("r_squared", "rsquared"), ("adj_r_squared", "rsquared_adj"), ("aic", "aic"),
                    ("pseudo_r_squared", "prsquared"), ("llf", "llf")]:
        v = getattr(m, attr, None)
        if v is not None and not callable(v):
            try:
                summary[k] = rnd(v)
            except Exception:
                pass
    conv = getattr(m, "converged", None) if fam == "mixed" else getattr(getattr(m, "mle_retvals", {}), "get", lambda *_: None)("converged")
    if conv is False:
        summary.setdefault("warnings", []).append("model did not converge; treat estimates with caution")
    if fam == "ols":
        resid = m.resid
        if len(resid) >= 3:
            summary["residual_normality_shapiro_p"] = rnd(stats.shapiro(resid[:5000]).pvalue, 3)
    return {"main": out}, summary
