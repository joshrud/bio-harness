"""Statistics server: every method on small synthetic data with known answers."""

import json

import anyio
import numpy as np
import pandas as pd
import pytest
from mcp.client.client import Client

from bioharness.cli import main
from bioharness.config import load_config
from bioharness.data.engine import DataEngine
from bioharness.plot.sandbox import CodeRejected
from bioharness.provenance.store import ProvenanceStore
from bioharness.servers import stats_server
from bioharness.servers.common import App
from bioharness.stats.service import check_formula, list_methods, run_analysis


@pytest.fixture(scope="module")
def proj(tmp_path_factory):
    d = tmp_path_factory.mktemp("stats")
    data = d / "data"
    data.mkdir()
    rng = np.random.default_rng(1)
    # groups
    g = pd.DataFrame({"group": np.repeat(["ctrl", "drugA", "drugB"], 10),
                      "donor": np.tile([f"d{i}" for i in range(10)], 3)})
    g["value"] = rng.normal(10, 1, 30) + np.where(g.group == "drugA", 3, 0)
    g["age"] = rng.integers(30, 70, 30)
    g["responder"] = (g["value"] > 11).astype(int)
    g.to_csv(data / "groups.csv", index=False)
    # survival
    n = 120
    arm = np.repeat(["placebo", "drug"], n // 2)
    t = rng.exponential(np.where(arm == "drug", 20, 10))
    c = rng.uniform(5, 40, n)
    pd.DataFrame({"usubjid": range(n), "arm": arm, "aval": np.minimum(t, c), "cnsr": (t > c).astype(int),
                  "stage": rng.choice(["I", "II"], n)}).to_csv(data / "adtte.csv", index=False)
    # dose response
    doses = np.repeat([0.001, 0.01, 0.1, 1, 10, 100], 3)
    rows = []
    for cpd, ec in [("A", 0.5), ("B", 5.0)]:
        resp = 100 / (1 + (doses / ec) ** 1.2) + rng.normal(0, 2, len(doses))
        rows += [{"compound": cpd, "conc_um": x, "viability": y} for x, y in zip(doses, resp)]
    pd.DataFrame(rows).to_csv(data / "dose.csv", index=False)
    # omics: 300 features x 8 samples, counts and intensities
    feats = [f"g{i}" for i in range(300)]
    samples = [f"s{i}" for i in range(8)]
    cond = ["ctrl"] * 4 + ["trt"] * 4
    mu = rng.gamma(2, 50, 300)
    eff = np.ones(300)
    eff[:30] = 6.0
    counts = np.array([[rng.negative_binomial(5, 5 / (5 + m * (e if c == "trt" else 1))) for c in cond]
                       for m, e in zip(mu, eff)])
    long = [{"gene": f, "sample": s, "count": int(counts[i, j]), "intensity": float(1048576.37 * (counts[i, j] + 1))}
            for i, f in enumerate(feats) for j, s in enumerate(samples)]
    pd.DataFrame(long).to_csv(data / "omics.csv", index=False)
    pd.DataFrame({"sample": samples, "condition": cond, "batch": ["b1", "b2"] * 4}).to_csv(data / "samples.csv", index=False)
    gs = [{"set": "UP_SET", "gene": f"g{i}"} for i in range(0, 40)] + \
         [{"set": "RANDOM", "gene": f"g{i}"} for i in range(100, 160)]
    pd.DataFrame(gs).to_csv(data / "genesets.csv", index=False)
    # microbiome
    mic = []
    for s in range(12):
        grp = "case" if s < 6 else "control"
        for tx in range(25):
            lam = 50 if (grp == "case" and tx < 5) else 10
            mic.append({"sample": f"m{s}", "taxon": f"t{tx}", "count": int(rng.poisson(lam)), "grp": grp})
    pd.DataFrame(mic).to_csv(data / "microbiome.csv", index=False)
    # qPCR
    q = []
    for s in range(6):
        grp = "ctrl" if s < 3 else "kd"
        for gene, base in [("GAPDH", 18), ("IL6", 25)]:
            for _ in range(3):
                shift = 2 if (gene == "IL6" and grp == "kd") else 0
                q.append({"sample": f"q{s}", "cond": grp, "target": gene, "ct": base + shift + rng.normal(0, 0.1)})
    pd.DataFrame(q).to_csv(data / "qpcr.csv", index=False)
    # ELISA standard curve + plate controls
    std = [0, 15.6, 31.25, 62.5, 125, 250, 500, 1000]
    el = []
    f4 = lambda x: 0.05 + (2.5 - 0.05) / (1 + (400 / max(x, 1e-9)) ** 1.1)  # noqa: E731
    for x in std:
        for _ in range(2):
            el.append({"well_type": "std", "sample": None, "conc": x, "od": f4(x) + rng.normal(0, 0.01), "dil": 1})
    for sid, x in [("u1", 100), ("u2", 300), ("u3", 2000)]:
        for _ in range(2):
            el.append({"well_type": "unk", "sample": sid, "conc": None, "od": f4(x) + rng.normal(0, 0.01), "dil": 2})
    for _ in range(8):
        el.append({"well_type": "pos", "sample": None, "conc": None, "od": 2.4 + rng.normal(0, 0.05), "dil": 1})
        el.append({"well_type": "neg", "sample": None, "conc": None, "od": 0.1 + rng.normal(0, 0.02), "dil": 1})
    pd.DataFrame(el).to_csv(data / "elisa.csv", index=False)
    # PK
    pk = []
    for sj in range(6):
        dose = 10 if sj < 3 else 30
        for tt in [0, 0.5, 1, 2, 4, 8, 12, 24]:
            cc = dose * (np.exp(-0.15 * tt) - np.exp(-1.5 * tt)) * (1 + rng.normal(0, 0.03))
            pk.append({"subj": f"p{sj}", "time_h": tt, "conc": max(cc, 0), "dose_mg": dose})
    pd.DataFrame(pk).to_csv(data / "pk.csv", index=False)
    assert main(["init", str(d), "--client", "none"]) == 0
    return d


@pytest.fixture(scope="module")
def env(proj):
    cfg = load_config(proj / "harness.yaml")
    return cfg, DataEngine(cfg), ProvenanceStore(cfg.runs_dir)


def go(env, sql, method, params, **kw):
    cfg, eng, store = env
    out = run_analysis(cfg, eng, store, sql, method, params, **kw)
    assert out["ok"], out.get("error")
    return out


def table(env, name):
    return env[1].fetch_df(f"SELECT * FROM results.{name}")


def test_methods_listed():
    m = list_methods()
    for k in ["compare_groups", "survival", "differential_features", "dose_response", "diversity", "qpcr_ddct",
              "standard_curve", "roc", "pk_nca", "power", "enrichment", "regression", "pca", "plate_qc",
              "agreement", "contingency", "correlation", "adjust_pvalues"]:
        assert k in m and m[k]["description"]


def test_compare_groups_auto_and_reference(env):
    out = go(env, "SELECT * FROM groups", "compare_groups", {"value": "value", "group": "group", "reference": "ctrl"},
             save_as="cmp")
    s = out["summary"]
    assert s["omnibus"]["p"] < 0.001
    t = table(env, "cmp")
    a = t[t.group1 == "drugA"].iloc[0]
    assert a.p_adj < 0.001 and a["diff"] > 2
    assert t[t.group1 == "drugB"].iloc[0].p_adj > 0.05
    assert "results.cmp_descriptives" in out["tables"]


def test_compare_groups_paired_and_by(env):
    out = go(env, "SELECT * FROM groups WHERE \"group\" IN ('ctrl','drugA')", "compare_groups",
             {"value": "value", "group": "group", "pair_id": "donor", "test": "paired_t"})
    assert out["summary"]["rows_used"] == 20
    out = go(env, "SELECT * FROM groups", "compare_groups", {"value": "value", "group": "group", "by": "responder"})
    assert "main" not in out["summary"]


def test_regression_and_formula_guard(env):
    out = go(env, "SELECT * FROM groups", "regression",
             {"formula": "value ~ C(group, Treatment('ctrl')) + age", "family": "ols"}, save_as="reg")
    t = table(env, "reg")
    assert t.loc[t.term.str.contains("drugA"), "p"].iloc[0] < 0.001
    go(env, "SELECT * FROM groups", "regression", {"formula": "responder ~ age", "family": "logistic"})
    with pytest.raises(CodeRejected):
        check_formula("value ~ __import__('os').system('x')")
    with pytest.raises(CodeRejected):
        check_formula("value ~ np.load('x')")
    check_formula("y ~ a:b + np.log(c) + Q('x y')")


def test_survival_with_cnsr(env):
    out = go(env, "SELECT * FROM adtte", "survival",
             {"time": "aval", "censor": "cnsr", "group": "arm", "group_order": ["placebo", "drug"],
              "covariates": ["stage"], "timepoints": [12]}, save_as="os")
    s = out["summary"]
    assert s["logrank"]["p"] < 0.05
    cox = table(env, "os_cox")
    hr = cox.loc[cox.term.str.startswith("arm"), "hazard_ratio"].iloc[0]
    assert 0.3 < hr < 0.8
    assert {"time", "survival", "at_risk", "group"} <= set(table(env, "os_curve").columns)


def test_dose_response(env):
    out = go(env, "SELECT * FROM dose", "dose_response",
             {"dose": "conc_um", "response": "viability", "group": "compound", "compare": True}, save_as="dr")
    t = table(env, "dr").set_index("group")
    assert 0.3 < t.loc["A", "ec50"] < 0.8 and 3 < t.loc["B", "ec50"] < 8
    assert out["summary"]["ec50_comparison"]["p"] < 0.001


def test_differential_features_methods(env):
    sql = "SELECT o.*, s.condition, s.batch FROM omics o JOIN samples s USING (sample)"
    out = go(env, sql, "differential_features",
             {"feature": "gene", "sample": "sample", "value": "count", "group": "condition", "case": "trt",
              "control": "ctrl"}, save_as="de")
    assert out["summary"]["method"] == "deseq2"
    de = table(env, "de")
    top = set(de.nsmallest(30, "p").feature)
    assert len(top & {f"g{i}" for i in range(30)}) >= 24
    out = go(env, sql, "differential_features",
             {"feature": "gene", "sample": "sample", "value": "intensity", "group": "condition", "case": "trt",
              "control": "ctrl", "covariates": ["batch"]}, save_as="prot")
    assert out["summary"]["method"] == "moderated_t" and out["summary"]["transform"] == "log2"
    pr = table(env, "prot")
    assert (pr[pr.feature.isin([f"g{i}" for i in range(30)])].log2fc > 1).mean() > 0.8
    for m in ["welch", "wilcoxon"]:
        go(env, sql, "differential_features", {"feature": "gene", "sample": "sample", "value": "intensity",
                                                "group": "condition", "method": m})


def test_enrichment(env):
    out = go(env, "SELECT * FROM results.prot", "enrichment",
             {"feature": "feature", "padj": "padj", "log2fc": "log2fc", "direction": "up"},
             extra_sql={"sets": "SELECT * FROM genesets"}, save_as="ora")
    t = table(env, "ora").set_index("set")
    assert t.loc["UP_SET", "padj"] < 0.01 and t.loc["RANDOM", "padj"] > 0.05


def test_diversity(env):
    out = go(env, "SELECT * FROM microbiome", "diversity",
             {"sample": "sample", "taxon": "taxon", "count": "count", "group": "grp"}, save_as="div")
    assert out["summary"]["permanova"]["p"] < 0.05
    assert {"PCo1", "PCo2"} <= set(table(env, "div_pcoa").columns)
    go(env, "SELECT * FROM microbiome", "diversity", {"sample": "sample", "taxon": "taxon", "count": "count",
                                                      "rarefy": 200})


def test_qpcr(env):
    go(env, "SELECT * FROM qpcr", "qpcr_ddct", {"sample": "sample", "target": "target", "ct": "ct", "group": "cond",
                                                "reference_genes": ["GAPDH"], "control": "ctrl"}, save_as="qp")
    t = table(env, "qp").set_index("group")
    assert abs(t.loc["kd", "fold_change"] - 0.25) < 0.05 and t.loc["kd", "p_vs_control"] < 0.01


def test_standard_curve_and_plate_qc(env):
    out = go(env, "SELECT * FROM elisa WHERE well_type IN ('std','unk')", "standard_curve",
             {"signal": "od", "concentration": "conc", "sample": "sample", "dilution": "dil", "model": "4pl"},
             save_as="elisa")
    t = table(env, "elisa").set_index("sample")
    assert abs(t.loc["u1", "mean_concentration"] - 200) < 30
    assert t.loc["u3", "any_out_of_range"]
    out = go(env, "SELECT * FROM elisa", "plate_qc", {"value": "od", "well_type": "well_type", "positive": "pos",
                                                      "negative": "neg"})
    assert out["summary"]["plates"][0]["z_prime"] > 0.7


def test_roc_agreement_corr_contingency(env):
    out = go(env, "SELECT * FROM groups", "roc", {"score": "value", "outcome": "responder"})
    assert out["summary"]["results"][0]["auc"] == 1.0
    go(env, "SELECT value AS a, value + 0.1 AS b FROM groups", "agreement", {"method1": "a", "method2": "b"})
    out = go(env, "SELECT * FROM groups", "correlation", {"x": "value", "y": "age"})
    assert out["summary"]["pairs"] == 1
    out = go(env, "SELECT * FROM groups", "contingency", {"row": "group", "col": "responder"})
    assert out["summary"]["result"]["p"] < 0.001


def test_pk_pca_power_adjust(env):
    out = go(env, "SELECT *, CASE WHEN dose_mg = 10 THEN 'low' ELSE 'high' END AS cohort FROM pk", "pk_nca",
             {"subject": "subj", "time": "time_h", "conc": "conc", "dose": "dose_mg", "group": "cohort"}, save_as="nca")
    t = table(env, "nca")
    assert np.allclose(t.half_life.astype(float), np.log(2) / 0.15, rtol=0.15)
    assert 0.8 < out["summary"]["dose_proportionality"]["power_model_slope"] < 1.2
    out = go(env, "SELECT o.*, s.condition FROM omics o JOIN samples s USING (sample)", "pca",
             {"feature": "gene", "sample": "sample", "value": "count", "log2": True, "top_n": 100})
    assert "condition" in out["preview"]
    out = go(env, "SELECT 1", "power", {"test": "t2", "effect_size": 0.8, "power": 0.8})
    assert out["summary"]["result"]["n_per_group"] == 26
    out = go(env, "SELECT 1", "power", {"test": "logrank", "hazard_ratio": 0.7, "power": 0.8})
    assert 240 < out["summary"]["result"]["events_needed"] < 255
    go(env, "SELECT * FROM results.prot", "adjust_pvalues", {"p": "p", "method": "holm"})


def test_reproducible_and_failure_message(env):
    cfg, eng, store = env
    out = go(env, "SELECT * FROM groups", "compare_groups", {"value": "value", "group": "group"})
    v = store.verify_run(out["run_id"])
    assert v["rerun_ok"] and all(x == "identical" for x in v["outputs"].values()), v
    bad = run_analysis(cfg, eng, store, "SELECT * FROM groups", "compare_groups", {"value": "nope", "group": "group"})
    assert not bad["ok"] and "Columns not in data" in bad["error"]


def test_stats_server_over_mcp(proj):
    app = App(proj / "harness.yaml")

    async def run():
        async with Client(stats_server.build(app)) as c:
            names = {t.name for t in (await c.list_tools()).tools}
            assert {"list_analyses", "run_analysis", "list_playbooks", "get_playbook"} <= names
            res = await c.call_tool("run_analysis", {"sql": "SELECT * FROM groups", "method": "compare_groups",
                                                     "params": {"value": "value", "group": "group"},
                                                     "save_as": "viamcp"})
            txt = "\n".join(x.text for x in res.content if x.type == "text")
            assert "results.viamcp" in txt
            assert json.loads((await c.call_tool("list_analyses", {})).content[0].text)["survival"]

    anyio.run(run)
