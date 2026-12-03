"""Every domain figure template renders on small synthetic data and reports a sensible summary."""

import numpy as np
import pandas as pd
import pytest

from bioharness.cli import main
from bioharness.config import load_config
from bioharness.data.engine import DataEngine
from bioharness.plot.service import make_figure
from bioharness.provenance.store import ProvenanceStore


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    d = tmp_path_factory.mktemp("domtpl")
    data = d / "data"
    data.mkdir()
    rng = np.random.default_rng(3)
    n = 80
    arm = np.repeat(["placebo", "drug"], n // 2)
    t = rng.exponential(np.where(arm == "drug", 20, 10))
    c = rng.uniform(5, 40, n)
    pd.DataFrame({"usubjid": [f"S{i:03d}" for i in range(n)], "arm": arm, "aval": np.minimum(t, c),
                  "cnsr": (t > c).astype(int), "best_pct": rng.normal(-10, 30, n),
                  "score": rng.normal(np.where(arm == "drug", 1, 0), 1), "resp": (rng.random(n) < np.where(arm == "drug", .6, .3)).astype(int),
                  "m1": rng.normal(10, 2, n)}).assign(m2=lambda x: x.m1 + rng.normal(0.3, 0.5, n)).to_csv(data / "trial.csv", index=False)
    pd.DataFrame({"term": ["arm[drug]", "age", "stage[II]"], "hazard_ratio": [0.55, 1.02, 1.6],
                  "hr_ci_low": [0.35, 0.99, 1.0], "hr_ci_high": [0.85, 1.05, 2.5], "p": [0.007, 0.2, 0.04],
                  "section": ["Treatment", "Baseline", "Baseline"]}).to_csv(data / "cox.csv", index=False)
    chrom = np.repeat([str(i) for i in range(1, 6)], 400)
    pv = rng.uniform(size=2000)
    pv[100:105] = [1e-10, 1e-12, 1e-9, 1e-8, 1e-11]
    pd.DataFrame({"chr": chrom, "bp": np.tile(np.arange(400) * 50000, 5), "p": pv,
                  "snp": [f"rs{i}" for i in range(2000)]}).to_csv(data / "gwas.csv", index=False)
    doses = np.repeat([0, 0.01, 0.1, 1, 10, 100], 3)
    rows = []
    for cpd, ec in [("A", .5), ("B", 5)]:
        y = 100 / (1 + (np.maximum(doses, 1e-9) / ec)) + rng.normal(0, 3, len(doses))
        rows += [{"cpd": cpd, "conc": x, "viab": v} for x, v in zip(doses, y)]
    pd.DataFrame(rows).to_csv(data / "dr.csv", index=False)
    std = [15.6, 31.25, 62.5, 125, 250, 500, 1000]
    f4 = lambda x: 0.05 + 2.45 / (1 + (400 / x) ** 1.1)  # noqa: E731
    sc = [{"conc": x, "od": f4(x), "calc": None} for x in std] + [{"conc": None, "od": f4(x), "calc": x} for x in (80, 2000)]
    pd.DataFrame(sc).to_csv(data / "elisa.csv", index=False)
    pd.DataFrame({"time": np.tile([0.5, 1, 2, 4, 8, 24], 6), "subj": np.repeat([f"p{i}" for i in range(6)], 6),
                  "dose": np.repeat(["10 mg", "30 mg"], 18),
                  "conc": np.abs(rng.normal(5, 1, 36)) * np.exp(-0.1 * np.tile([0.5, 1, 2, 4, 8, 24], 6))}).to_csv(data / "pk.csv", index=False)
    pd.DataFrame({"gene": [f"g{i}" for i in range(500)], "baseMean": rng.lognormal(5, 1.5, 500),
                  "lfc": rng.normal(0, 1, 500), "padj": rng.uniform(size=500) ** 3}).to_csv(data / "de.csv", index=False)
    cells = 600
    pd.DataFrame({"cell": range(cells), "UMAP_1": rng.normal(np.repeat([0, 5, 10], 200), 1),
                  "UMAP_2": rng.normal(np.repeat([0, 5, 0], 200), 1), "cluster": np.repeat(["T", "B", "Mono"], 200),
                  "CD3E": rng.gamma(np.repeat([3, .2, .2], 200), 1)}).to_csv(data / "cells.csv", index=False)
    long = [{"cell": i, "cluster": ["T", "B", "Mono"][i // 200], "gene": g,
             "expr": max(0, rng.normal(2 if (g, i // 200) in {("CD3E", 0), ("MS4A1", 1), ("LYZ", 2)} else 0, 1))}
            for i in range(0, cells, 3) for g in ["CD3E", "MS4A1", "LYZ"]]
    pd.DataFrame(long).to_csv(data / "cells_long.csv", index=False)
    pd.DataFrame({"set": [f"SET_{i}" for i in range(20)], "padj": rng.uniform(size=20) ** 4,
                  "gene_ratio": rng.uniform(0.05, 0.4, 20), "overlap": rng.integers(3, 40, 20)}).to_csv(data / "ora.csv", index=False)
    mic = [{"sample": f"m{s}", "taxon": f"Genus{t}", "count": int(rng.poisson(50 if t < 3 else 5)), "grp": "case" if s < 6 else "ctrl"}
           for s in range(12) for t in range(15)]
    pd.DataFrame(mic).to_csv(data / "mic.csv", index=False)
    pd.DataFrame({"sample": [f"m{i}" for i in range(12)], "PCo1": rng.normal(np.repeat([-1, 1], 6), .4),
                  "PCo2": rng.normal(0, .5, 12), "grp": np.repeat(["case", "ctrl"], 6)}).to_csv(data / "pcoa.csv", index=False)
    pd.DataFrame({"Tumor_Sample_Barcode": rng.choice([f"T{i}" for i in range(30)], 70),
                  "Hugo_Symbol": rng.choice(["TP53", "KRAS", "EGFR", "PIK3CA", "APC"], 70, p=[.35, .25, .15, .15, .1]),
                  "Variant_Classification": rng.choice(["Missense_Mutation", "Nonsense_Mutation", "Frame_Shift_Del"], 70)}
                 ).to_csv(data / "maf.csv", index=False)
    wells = [{"plate": pl, "well": f"{r}{c:02d}", "signal": rng.normal(100, 5) + (20 if r in "AH" else 0)}
             for pl in ("P1", "P2") for r in "ABCDEFGH" for c in range(1, 13)]
    pd.DataFrame(wells).to_csv(data / "plate.csv", index=False)
    pd.DataFrame({"sample": np.repeat(["s1", "s2"], 3000), "CD4": rng.lognormal(7, 1.2, 6000),
                  "CD8": rng.lognormal(6, 1.5, 6000)}).to_csv(data / "flow.csv", index=False)
    pd.DataFrame({"node_id": range(5), "parent_id": [None, 0, 1, 1, 0], "name": [None, None, "A", "B", "C"],
                  "branch_length": [None, .3, .1, .2, .4], "host": [None, None, "human", "pig", "human"]}).to_csv(data / "tree.csv", index=False)
    pd.DataFrame({"gene": [f"g{i}" for i in range(300)], "lfc": rng.normal(0, 1, 300)}).to_csv(data / "screen.csv", index=False)
    assert main(["init", str(d), "--client", "none"]) == 0
    cfg = load_config(d / "harness.yaml")
    return cfg, DataEngine(cfg), ProvenanceStore(cfg.runs_dir)


CASES = [
    ("pie", "SELECT * FROM mic", {"category": "taxon", "value": "count", "facet": "grp", "top_n": 5}),
    ("genome_track", "SELECT * FROM gwas", {"chrom": "chr", "start": "bp", "y": "p", "kind": "points"}),
    ("kaplan_meier", "SELECT * FROM trial", {"time": "aval", "censor": "cnsr", "group": "arm", "time_unit": "months"}),
    ("forest", "SELECT * FROM cox", {"label": "term", "estimate": "hazard_ratio", "ci_low": "hr_ci_low",
                                     "ci_high": "hr_ci_high", "p": "p", "group": "section", "favours": ["drug", "placebo"]}),
    ("manhattan", "SELECT * FROM gwas", {"chrom": "chr", "pos": "bp", "p": "p", "label": "snp"}),
    ("qq", "SELECT * FROM gwas", {"p": "p"}),
    ("dose_response", "SELECT * FROM dr", {"dose": "conc", "response": "viab", "group": "cpd", "dose_unit": "µM"}),
    ("standard_curve", "SELECT * FROM elisa", {"concentration": "conc", "signal": "od", "calculated": "calc", "unit": "pg/mL"}),
    ("roc", "SELECT * FROM trial", {"score": "score", "outcome": "resp"}),
    ("bland_altman", "SELECT * FROM trial", {"method1": "m1", "method2": "m2"}),
    ("waterfall", "SELECT * FROM trial", {"value": "best_pct", "color_by": "arm"}),
    ("swimmer", "SELECT * FROM trial LIMIT 15", {"id": "usubjid", "end": "aval", "color_by": "arm"}),
    ("pk_profile", "SELECT * FROM pk", {"time": "time", "conc": "conc", "group": "dose", "subject": "subj"}),
    ("ma", "SELECT * FROM de", {"mean": "baseMean", "fc": "lfc", "p": "padj", "label": "gene"}),
    ("embedding", "SELECT * FROM cells", {"x": "UMAP_1", "y": "UMAP_2", "color": "cluster"}),
    ("embedding", "SELECT * FROM cells", {"x": "UMAP_1", "y": "UMAP_2", "color": "CD3E"}),
    ("dotplot", "SELECT * FROM cells_long", {"feature": "gene", "group": "cluster", "value": "expr"}),
    ("enrichment", "SELECT * FROM ora", {"term": "set", "p": "padj"}),
    ("rank", "SELECT * FROM screen", {"value": "lfc", "label": "gene", "highlight": ["g7"]}),
    ("composition", "SELECT * FROM mic", {"sample": "sample", "category": "taxon", "value": "count", "group": "grp", "top_n": 5}),
    ("ordination", "SELECT * FROM pcoa", {"x": "PCo1", "y": "PCo2", "group": "grp", "x_var": 0.4, "y_var": 0.2}),
    ("oncoprint", "SELECT * FROM maf", {"sample": "Tumor_Sample_Barcode", "gene": "Hugo_Symbol",
                                        "alteration": "Variant_Classification"}),
    ("plate_heatmap", "SELECT * FROM plate", {"value": "signal", "well": "well", "plate": "plate"}),
    ("density2d", "SELECT * FROM flow", {"x": "CD4", "y": "CD8", "facet": "sample", "gate_x": 1000, "gate_y": 400}),
    ("histogram", "SELECT * FROM trial", {"x": "m1", "hue": "arm", "kind": "both"}),
    ("tree", "SELECT * FROM tree", {"color": "host"}),
]


@pytest.mark.parametrize("template,sql,params", CASES, ids=[f"{c[0]}-{i}" for i, c in enumerate(CASES)])
def test_template_renders(env, template, sql, params):
    cfg, eng, store = env
    res = make_figure(cfg, eng, store, sql, template=template, params=params, request=f"test {template}")
    assert res["ok"], res.get("error")
    assert res["summary"]["template"] == template
    s = res["summary"]
    if template == "kaplan_meier":
        assert s["logrank_p"] < 0.05 and set(s["median_survival"]) == {"placebo", "drug"}
    if template == "manhattan":
        assert s["independent_loci_1mb"] >= 1 and "lambda_gc" in s
    if template == "dose_response":
        assert 0.2 < s["fits"]["A"]["ec50"] < 1.5
    if template == "standard_curve":
        assert s["unknowns_out_of_range"] == 1
    if template == "plate_heatmap":
        assert s["format"] == "96-well"
    if template == "density2d":
        assert "transform" in s and len(s["quadrants_pct"]) == 2
