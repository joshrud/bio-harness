from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Per-feature differential testing between two groups with Benjamini-Hochberg FDR, for any omics table: "
    "genes (RNA-seq counts -> DESeq2), proteins (MaxQuant/DIA-NN intensities, Olink NPX, SomaScan), metabolites, "
    "lipids, taxa, peaks, CpG beta values, CRISPR guides. Methods: deseq2 (raw integer counts), moderated_t "
    "(limma-style empirical-Bayes t, good default for log intensities, supports covariates such as batch or "
    "donor for paired designs), welch, wilcoxon. Optional log2/CLR transform, median/CPM/total-sum normalisation, "
    "minimum-valid-values filter and half-minimum imputation. Input is LONG format: one row per feature x sample, "
    "with the group (and covariates) joined on. Output: one row per feature with log2fc, p, padj."
)
PARAMS = {
    "feature": "required: feature id column (gene, protein, metabolite, taxon ...)",
    "sample": "required: sample id column",
    "value": "required: abundance column (raw counts for deseq2)",
    "group": "required: condition column",
    "case": "group level of interest (numerator)",
    "control": "reference group level (denominator)",
    "method": "auto (default: deseq2 for integer counts, else moderated_t) | deseq2 | moderated_t | welch | wilcoxon",
    "covariates": "optional list of sample-level columns to adjust for (deseq2, moderated_t), e.g. ['batch'] or ['donor']",
    "transform": "auto (default) | none | log2 | log2p1 | clr. auto: log2 for unlogged intensities, none for counts with deseq2",
    "normalize": "none (default) | median | cpm | tss (relative abundance). Applied before the transform",
    "min_valid": "minimum non-missing values per group to test a feature (default 2)",
    "impute": "none (default) | halfmin (replace missing with half the feature minimum, after filtering)",
    "zero_is_missing": "treat 0 as missing (default: true for intensities, false for counts)",
}
REQUIRES = ["scipy"]


def _trigamma_inverse(x):
    from scipy.special import polygamma

    y = 0.5 + 1 / x
    for _ in range(50):
        tri = polygamma(1, y)
        dif = tri * (1 - tri / x) / polygamma(2, y)
        y = y + dif
        if np.all(-dif / y < 1e-8):
            break
    return y


def _squeeze(s2, df):
    """limma's fitFDist + squeezeVar (moment estimates of the prior d0, s0^2)."""
    from scipy.special import digamma, polygamma

    ok = (s2 > 0) & np.isfinite(s2) & (df > 0)
    if ok.sum() < 3:
        return s2, df, np.inf, np.nan
    z = np.log(s2[ok])
    d = df[ok]
    e = z - digamma(d / 2) + np.log(d / 2)
    emean = e.mean()
    evar = ((e - emean) ** 2).sum() / (len(e) - 1) - polygamma(1, d / 2).mean()
    if evar > 0:
        d0 = 2 * _trigamma_inverse(evar)
        s0 = np.exp(emean + digamma(d0 / 2) - np.log(d0 / 2))
        post = (d0 * s0 + df * s2) / (d0 + df)
        return post, df + d0, d0, s0
    s0 = np.exp(emean)
    return np.full_like(s2, s0), np.full_like(df, np.inf), np.inf, s0


def _design(meta, group, case, covs):
    X = pd.DataFrame({"intercept": 1.0, "_group": (meta[group] == case).astype(float)}, index=meta.index)
    for c in covs:
        if (pd.api.types.is_object_dtype(meta[c]) or pd.api.types.is_string_dtype(meta[c])) or str(meta[c].dtype) == "category" or meta[c].nunique() < 10 and meta[c].dtype != float:
            X = X.join(pd.get_dummies(meta[c].astype(str), prefix=c, drop_first=True).astype(float))
        else:
            X[c] = pd.to_numeric(meta[c], errors="coerce")
    return X


def _moderated(mat, meta, p, case, covs, summary):
    X = _design(meta, p["group"], case, covs)
    coefs, s2s, dfs, unsc = [], [], [], []
    for feat, row in mat.iterrows():
        y = row.to_numpy(float)
        ok = ~np.isnan(y)
        Xi = X.to_numpy()[ok]
        n, k = Xi.shape
        if n <= k or np.linalg.matrix_rank(Xi) < k:
            coefs.append(np.nan), s2s.append(np.nan), dfs.append(0), unsc.append(np.nan)
            continue
        beta, *_ = np.linalg.lstsq(Xi, y[ok], rcond=None)
        res = y[ok] - Xi @ beta
        dfi = n - k
        cov = np.linalg.inv(Xi.T @ Xi)
        coefs.append(beta[1]), s2s.append((res ** 2).sum() / dfi), dfs.append(dfi), unsc.append(np.sqrt(cov[1, 1]))
    coef, s2, df, us = map(np.asarray, (coefs, s2s, dfs, unsc))
    df = df.astype(float)
    post, dft, d0, s0 = _squeeze(s2, df)
    t = coef / (np.sqrt(post) * us)
    pv = 2 * stats.t.sf(np.abs(t), dft)
    summary["prior_df"] = rnd(d0, 4)
    summary["prior_var"] = rnd(s0, 4)
    return coef, t, pv


def _deseq2(counts, meta, p, case, control, covs, summary):
    from pydeseq2.dds import DeseqDataSet
    from pydeseq2.ds import DeseqStats

    md = pd.DataFrame(index=meta.index)
    md["condition"] = meta[p["group"]].astype(str).values
    names = []
    for i, c in enumerate(covs):
        nm = f"cov{i}"
        md[nm] = meta[c].astype(str).values
        names.append(nm)
    design = "~" + " + ".join(names + ["condition"])
    counts = counts.T.fillna(0).round().astype(int)
    keep = counts.sum(axis=0) >= int(p.get("min_total_count", 10))
    summary["features_filtered_low_counts"] = int((~keep).sum())
    counts = counts.loc[:, keep]
    dds = DeseqDataSet(counts=counts, metadata=md, design=design, quiet=True, n_cpus=1)
    dds.deseq2()
    ds = DeseqStats(dds, contrast=["condition", str(case), str(control)], quiet=True, n_cpus=1)
    ds.summary()
    r = ds.results_df
    out = pd.DataFrame({"feature": r.index, "baseMean": r["baseMean"].values, "log2fc": r["log2FoldChange"].values,
                        "lfcSE": r["lfcSE"].values, "stat": r["stat"].values, "p": r["pvalue"].values,
                        "padj": r["padj"].values})
    summary["design"] = design.replace("condition", p["group"])
    return out


def run(df, p, tables=None):
    summary = {"analysis": "differential_features"}
    f, s, v, g = p.get("feature"), p.get("sample"), p.get("value"), p.get("group")
    covs = as_list(p.get("covariates"))
    require(df, f, s, v, g, *covs)
    df = df.copy()
    df[v] = numeric(df, v, summary)
    df = df.dropna(subset=[f, s, g])
    levels = ordered(df[g])
    case, control = p.get("case"), p.get("control")
    if case is None or control is None:
        if len(levels) != 2:
            raise AnalysisError(f"'{g}' has levels {levels}; say which is `case` and which is `control`.")
        control, case = (control or [x for x in levels if x != case][0], case or [x for x in levels if x != control][0])
        summary.setdefault("choices", []).append(f"case = {case!r}, control = {control!r}")
    for lv in (case, control):
        if lv not in levels:
            raise AnalysisError(f"'{lv}' is not a level of {g}: {levels}")
    df = df[df[g].isin([case, control])]
    meta = df.drop_duplicates(s).set_index(s)[[g, *covs]]
    if df.groupby(s)[g].nunique().max() > 1:
        raise AnalysisError("Some samples belong to more than one group; check the join.")
    mat = df.pivot_table(index=f, columns=s, values=v, aggfunc="mean")
    if df.duplicated([f, s]).any():
        summary.setdefault("warnings", []).append("duplicate feature x sample rows were averaged")
    mat = mat[meta.index.intersection(mat.columns)]
    meta = meta.loc[mat.columns]
    vals = mat.to_numpy(float)
    finite = vals[np.isfinite(vals)]
    is_int = len(finite) > 0 and (finite >= 0).all() and bool(np.all(finite == np.round(finite))) and finite.max() > 50
    # MS intensities (MaxQuant LFQ, Spectronaut) are often whole numbers too, but sit around 1e5-1e10 with no
    # zeros (undetected = missing), whereas sequencing counts have many small values and zeros.
    intensity_like = is_int and float(np.median(finite)) > 1e4 and float((finite == 0).mean()) < 0.01
    is_counts = is_int and not intensity_like
    if intensity_like:
        summary.setdefault("choices", []).append(
            "whole-number values, but on an intensity scale (median > 10,000, no zeros): treated as intensities, not counts")
    method = p.get("method", "auto")
    if method == "auto":
        method = "deseq2" if is_counts else "moderated_t"
        summary.setdefault("choices", []).append(
            f"method '{method}' ({'values are non-negative integers: raw counts' if is_counts else 'continuous values'})")
    summary["method"] = method
    nc, nk = int((meta[g] == case).sum()), int((meta[g] == control).sum())
    summary.update({"case": case, "control": control, "n_case": nc, "n_control": nk, "features_in": int(len(mat))})
    if min(nc, nk) < 2:
        raise AnalysisError(f"Need at least 2 samples per group (case {nc}, control {nk}).")
    if method == "deseq2":
        if not is_counts:
            raise AnalysisError("deseq2 needs raw integer counts; use moderated_t for normalised or log values.")
        out = _deseq2(mat, meta, p, case, control, covs, summary)
    else:
        zero_missing = p.get("zero_is_missing", not is_counts)
        if zero_missing:
            mat = mat.mask(mat == 0)
        norm = p.get("normalize", "none")
        if norm == "cpm":
            mat = mat / mat.sum() * 1e6
        elif norm == "tss":
            mat = mat / mat.sum()
        tr = p.get("transform", "auto")
        if tr == "auto":
            q99 = np.nanpercentile(mat.to_numpy(float), 99) if mat.notna().any().any() else 0
            nonneg = (mat.fillna(0) >= 0).all().all()
            tr = ("log2p1" if is_counts or norm in ("cpm",) else "log2") if (nonneg and q99 > 100) else "none"
            summary.setdefault("choices", []).append(
                f"transform '{tr}' ({'values look unlogged (99th percentile ' + format(q99, '.3g') + ')' if tr != 'none' else 'values look already on a log or small scale'})")
        if tr == "log2":
            mat = np.log2(mat.where(mat > 0))
        elif tr == "log2p1":
            mat = np.log2(mat + 1)
        elif tr == "clr":
            pc = mat.fillna(0) + 0.5
            lg = np.log(pc)
            mat = (lg - lg.mean()) / np.log(2)
        if norm == "median":
            mat = mat - mat.median() + mat.median().median()
        summary["transform"] = tr
        summary["normalize"] = norm
        mv = int(p.get("min_valid", 2))
        ok = (mat.loc[:, meta[g] == case].notna().sum(axis=1) >= mv) & (mat.loc[:, meta[g] == control].notna().sum(axis=1) >= mv)
        summary["features_filtered_min_valid"] = int((~ok).sum())
        mat = mat[ok]
        if p.get("impute") == "halfmin":
            n_imp = int(mat.isna().sum().sum())
            mat = mat.apply(lambda r: r.fillna(r.min() - 1 if tr in ("log2", "log2p1", "clr") else r.min() / 2), axis=1)
            summary.setdefault("notes", []).append(f"{n_imp} missing values imputed (half minimum per feature)")
        a = mat.loc[:, meta[g] == case]
        b = mat.loc[:, meta[g] == control]
        out = pd.DataFrame({"feature": mat.index, "mean_case": a.mean(axis=1).values, "mean_control": b.mean(axis=1).values,
                            "n_case": a.notna().sum(axis=1).values, "n_control": b.notna().sum(axis=1).values})
        out["log2fc"] = out["mean_case"] - out["mean_control"]
        if tr == "none":
            summary.setdefault("notes", []).append("log2fc is the difference in means on the scale given (assumed log2)")
        if method == "moderated_t":
            coef, t, pv = _moderated(mat, meta, p, case, covs, summary)
            out["log2fc"] = coef if covs else out["log2fc"]
            out["stat"], out["p"] = t, pv
        elif method == "welch":
            if covs:
                summary.setdefault("warnings", []).append("welch ignores covariates; use moderated_t to adjust")
            r = stats.ttest_ind(a, b, axis=1, equal_var=False, nan_policy="omit")
            out["stat"], out["p"] = np.asarray(r.statistic, float), np.asarray(r.pvalue, float)
        elif method == "wilcoxon":
            pv, st = [], []
            for i in range(len(mat)):
                x, y = a.iloc[i].dropna(), b.iloc[i].dropna()
                r = stats.mannwhitneyu(x, y) if len(x) and len(y) else None
                st.append(r.statistic if r else np.nan), pv.append(r.pvalue if r else np.nan)
            out["stat"], out["p"] = st, pv
        else:
            raise AnalysisError(f"Unknown method '{method}'")
        out["padj"] = bh(out["p"])
    out = out.sort_values("p", na_position="last").reset_index(drop=True)
    sig = out[(out["padj"] < 0.05)]
    summary.update({"features_tested": int(out["p"].notna().sum()), "significant_padj_0.05": int(len(sig)),
                    "up": int((sig["log2fc"] > 0).sum()), "down": int((sig["log2fc"] < 0).sum()),
                    "top": out.head(10)[["feature", "log2fc", "p", "padj"]].round(6).to_dict("records")})
    return {"main": out}, summary
