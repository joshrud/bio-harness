from ._common import *  # noqa: F401,F403  (bio-harness: stripped when inlined)

DESCRIPTION = (
    "Relative qPCR quantification. Averages technical replicate Cts, computes delta-Ct against one or more "
    "reference genes (geometric mean), delta-delta-Ct against the control group, and fold change 2^-ddCt "
    "(or Pfaffl with per-gene efficiencies). Tests each group against control on delta-Ct (Welch t) and gives "
    "fold change with a 95% CI."
)
PARAMS = {
    "sample": "required: biological sample column",
    "target": "required: gene/target column",
    "ct": "required: Ct (Cq) column",
    "group": "required: condition column",
    "reference_genes": "required: list of housekeeping genes, e.g. ['GAPDH', 'ACTB']",
    "control": "required: control level of group",
    "efficiency": "optional dict {gene: amplification efficiency, 2.0 = 100%}; default 2 for all",
    "undetermined_ct": "optional: Ct to use for 'Undetermined' wells (default: leave them out)",
    "max_rep_sd": "flag technical replicates whose Ct SD exceeds this (default 0.5)",
}
REQUIRES = ["scipy"]


def run(df, p, tables=None):
    summary = {"analysis": "qpcr_ddct"}
    s, t, ct, g = p.get("sample"), p.get("target"), p.get("ct"), p.get("group")
    refs = as_list(p.get("reference_genes"))
    ctrl = p.get("control")
    require(df, s, t, ct, g)
    if not refs or ctrl is None:
        raise AnalysisError("Give reference_genes (list) and control (the control group).")
    df = df.copy()
    raw = df[ct]
    df[ct] = pd.to_numeric(raw, errors="coerce")
    und = int(df[ct].isna().sum() - raw.isna().sum())
    if und:
        if p.get("undetermined_ct") is not None:
            df.loc[df[ct].isna() & raw.notna(), ct] = float(p["undetermined_ct"])
            summary.setdefault("notes", []).append(f"{und} undetermined wells set to Ct {p['undetermined_ct']}")
        else:
            summary.setdefault("warnings", []).append(f"{und} undetermined/non-numeric Ct wells left out")
    df = drop_na(df, [s, t, ct, g], summary)
    missing_refs = [r for r in refs if r not in set(df[t])]
    if missing_refs:
        raise AnalysisError(f"Reference genes not found in '{t}': {missing_refs}")
    if ctrl not in set(df[g]):
        raise AnalysisError(f"Control '{ctrl}' not in '{g}': {ordered(df[g])}")
    eff = {k: float(v) for k, v in (p.get("efficiency") or {}).items()}
    rep = df.groupby([s, g, t])[ct].agg(["mean", "std", "size"]).reset_index()
    noisy = rep[rep["std"] > float(p.get("max_rep_sd", 0.5))]
    if len(noisy):
        summary.setdefault("warnings", []).append(
            f"{len(noisy)} sample/target pairs have technical-replicate Ct SD > {p.get('max_rep_sd', 0.5)}")
    wide = rep.pivot_table(index=[s, g], columns=t, values="mean")
    targets = [c for c in wide.columns if c not in refs]
    use_eff = bool(eff)
    rows = []
    for tg in targets:
        e_t = eff.get(tg, 2.0)
        for (sm, grp), r in wide.iterrows():
            if pd.isna(r[tg]) or r[refs].isna().any():
                continue
            ref_ct = r[refs].mean()
            rows.append({"sample": sm, "group": grp, "target": tg, "ct_target": r[tg], "ct_reference": ref_ct,
                         "delta_ct": r[tg] - ref_ct, "_e_t": e_t,
                         "_e_r": float(np.exp(np.mean([np.log(eff.get(x, 2.0)) for x in refs])))})
    ps = pd.DataFrame(rows)
    if ps.empty:
        raise AnalysisError("No sample had both target and reference Cts.")
    res_rows = []
    for tg, sub in ps.groupby("target"):
        c = sub[sub["group"] == ctrl]
        if c.empty:
            continue
        cmean = c["delta_ct"].mean()
        c_t, c_r = c["ct_target"].mean(), c["ct_reference"].mean()
        ps.loc[sub.index, "ddct"] = sub["delta_ct"] - cmean
        if use_eff:
            fc = (sub["_e_t"] ** (c_t - sub["ct_target"])) / (sub["_e_r"] ** (c_r - sub["ct_reference"]))
        else:
            fc = 2.0 ** -(sub["delta_ct"] - cmean)
        ps.loc[sub.index, "fold_change"] = fc
        for grp, gs in sub.groupby("group"):
            dd = gs["delta_ct"] - cmean
            n = len(dd)
            m = dd.mean()
            se = dd.std(ddof=1) / np.sqrt(n) if n > 1 else np.nan
            tc = stats.t.ppf(0.975, n - 1) if n > 1 else np.nan
            row = {"target": tg, "group": grp, "n": n, "mean_delta_ct": rnd(gs["delta_ct"].mean()),
                   "mean_ddct": rnd(m), "fold_change": rnd(2 ** -m),
                   "fc_ci_low": rnd(2 ** -(m + tc * se)), "fc_ci_high": rnd(2 ** -(m - tc * se))}
            if grp != ctrl and n >= 2 and len(c) >= 2:
                tt = stats.ttest_ind(gs["delta_ct"], c["delta_ct"], equal_var=False)
                row.update({"p_vs_control": float(tt.pvalue), "test": "Welch t on delta-Ct"})
            res_rows.append(row)
    out = pd.DataFrame(res_rows)
    if "p_vs_control" in out:
        out["p_adj_bh"] = bh(out["p_vs_control"])
    summary.update({"reference_genes": refs, "control": ctrl, "targets": targets,
                    "method": "Pfaffl (efficiency-corrected)" if use_eff else "Livak 2^-ddCt"})
    return {"main": out, "per_sample": ps.drop(columns=["_e_t", "_e_r"]), "replicates": rep}, summary
