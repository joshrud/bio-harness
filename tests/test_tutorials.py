"""Tutorial catalog integrity (offline), the new analyses and templates on synthetic data with known answers, and
an opt-in end-to-end replay of every tutorial on its real public data (BIOHARNESS_TUTORIAL_NETWORK=1)."""

import ast
import os
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bioharness.cli import main
from bioharness.config import load_config
from bioharness.data.engine import DataEngine
from bioharness.plot.service import make_figure
from bioharness.provenance.store import ProvenanceStore
from bioharness.stats.service import list_methods, run_analysis
from bioharness.tutorials import DATASETS, DOMAINS, TUTORIALS, load_catalog, tutorial_markdown, verify

TEMPLATES = {p.stem for p in (Path(__file__).parents[1] / "src/bioharness/plot/templates").glob("*.py")
             if not p.stem.startswith("_")}


def _checks():
    load_catalog()
    for t in TUTORIALS.values():
        for i, s in enumerate(t.steps, 1):
            for c in (s.check if isinstance(s.check, list) else [s.check] if s.check else []):
                yield t, i, c


def test_catalog_is_consistent():
    load_catalog()
    assert len(TUTORIALS) >= 30 and len(DOMAINS) >= 15
    methods = set(list_methods())
    for t in TUTORIALS.values():
        assert t.dataset in DATASETS and t.domain in DOMAINS, t.id
        assert re.fullmatch(r"[a-z0-9-]+", t.id) and t.steps and t.learn, t.id
        for s in t.steps:
            assert s.prompt.strip() and s.expect.strip(), t.id
            assert s.check or s.verify is None, f"{t.id}: verify without check"
    for t, i, c in _checks():
        kinds = {"analysis", "plot", "query"} & set(c)
        assert len(kinds) == 1, (t.id, i)
        if "analysis" in c:
            assert c["analysis"] in methods, (t.id, i, c["analysis"])
        if "plot" in c:
            assert c["plot"] in TEMPLATES, (t.id, i, c["plot"])
    for ds in DATASETS.values():
        assert ds.citation and ds.license and ds.homepage.startswith("https://"), ds.key
        for r in ds.remotes:
            assert re.fullmatch(r"[0-9a-f]{64}", r.sha256), (ds.key, r.name)
            assert r.url.startswith("https://") and "/master/" not in r.url and "/main/" not in r.url, r.url
        assert ds.key in tutorial_markdown(ds) or ds.title in tutorial_markdown(ds)


def test_every_domain_has_a_tutorial_and_ids_are_documented():
    load_catalog()
    docs = Path(__file__).parents[1] / "docs" / "tutorials"
    for key in DOMAINS:
        assert any(t.domain == key for t in TUTORIALS.values()), key
        page = (docs / f"{key}.md").read_text()
        for t in (t for t in TUTORIALS.values() if t.domain == key):
            assert f'id="{t.id}"' in page, f"docs/tutorials/{key}.md is stale: run scripts/make_tutorial_docs.py"


def test_tutorial_cli_lists(capsys):
    assert main(["tutorial", "list"]) == 0
    out = capsys.readouterr()
    assert "sc-qc" in out.out + out.err and "mg-hgt" in out.out + out.err


def test_tutorial_cli_unknown_id():
    assert main(["tutorial", "no-such-tutorial", "--client", "none"]) == 2


# ------------------------------------------------------------------ new analyses and templates, synthetic data
@pytest.fixture(scope="module")
def env(tmp_path_factory):
    d = tmp_path_factory.mktemp("tut")
    data = d / "data"
    data.mkdir()
    rng = np.random.default_rng(7)
    # CRISPR: 300 genes x 4 guides, 20 essential genes drop out at the final time point
    rows = []
    for gi in range(300):
        ess = gi < 20
        for k in range(4):
            base = rng.lognormal(6, 0.5)
            for s, t in [("r1_t0", "initial"), ("r2_t0", "initial"), ("r1_t1", "final"), ("r2_t1", "final")]:
                mu = base * (0.1 if ess and t == "final" else 1.0) * (2 if s.endswith("t1") else 1)
                rows.append({"guide": f"G{gi}_{k}", "gene": f"GENE{gi}", "sample": s, "count": rng.poisson(mu),
                             "timepoint": t})
    pd.DataFrame(rows).to_csv(data / "guides.csv", index=False)
    # HGT: 400 genes with balanced codon usage, 8 neighbours (genes 200-207) built from AT-rich codons
    gc_codons = ["GCC", "GGC", "CTG", "GAC", "AAG", "CGC", "ACC", "GTG", "CAG", "TTC"]
    at_codons = ["GCA", "GGA", "TTA", "GAT", "AAA", "AGA", "ACA", "GTA", "CAA", "TTT"]
    genes = []
    for i in range(400):
        pool = at_codons if 200 <= i < 208 else gc_codons + at_codons[:3]
        seq = "ATG" + "".join(rng.choice(pool, 200)) + "TAA"
        genes.append({"locus": f"b{i:04d}", "start": i * 1000, "end": i * 1000 + 606, "sequence": seq,
                      "name": "intA" if i == 200 else f"gene{i}"})
    pd.DataFrame(genes).to_csv(data / "cds.csv", index=False)
    # copy number: 3 samples x 2 chromosomes; sample s1 amplifies a 1 Mb block on chr1 around "GENEX"
    seg = []
    for s in ["s1", "s2", "s3"]:
        for c in ["1", "2"]:
            if s == "s1" and c == "1":
                seg += [{"sample": s, "chrom": c, "start": 1, "end": 10_000_000, "log2": 0.0},
                        {"sample": s, "chrom": c, "start": 10_000_001, "end": 11_000_000, "log2": 1.5},
                        {"sample": s, "chrom": c, "start": 11_000_001, "end": 50_000_000, "log2": 0.0}]
            else:
                seg.append({"sample": s, "chrom": c, "start": 1, "end": 50_000_000, "log2": -0.5 if c == "2" else 0.0})
    pd.DataFrame(seg).to_csv(data / "segments.csv", index=False)
    pd.DataFrame({"gene": ["GENEX", "GENEY"], "chrom": ["1", "2"], "start": [10_400_000, 20_000_000],
                  "end": [10_500_000, 20_100_000]}).to_csv(data / "genes.csv", index=False)
    pd.DataFrame({"taxon": list("ABCDE") * 2, "abundance": [50, 20, 15, 10, 5, 5, 10, 15, 20, 50],
                  "site": ["gut"] * 5 + ["skin"] * 5}).to_csv(data / "taxa.csv", index=False)
    assert main(["init", str(d), "--client", "none"]) == 0
    cfg = load_config(d / "harness.yaml")
    return cfg, DataEngine(cfg), ProvenanceStore(cfg.runs_dir)


def _go(env, sql, method, params, **kw):
    out = run_analysis(*env, sql, method, params, **kw)
    assert out["ok"], out.get("error")
    return out


def test_crispr_screen_finds_essential_genes(env):
    out = _go(env, "SELECT * FROM guides", "crispr_screen",
              {"guide": "guide", "gene": "gene", "sample": "sample", "count": "count", "group": "timepoint",
               "case": "final", "control": "initial", "permutations": 2000}, save_as="scr")
    s = out["summary"]
    top = {r["gene"] for r in s["top_depleted"]}
    assert len(top & {f"GENE{i}" for i in range(20)}) >= 14
    assert 15 <= s["depleted_fdr_0.1"] <= 30 and s["enriched_fdr_0.1"] <= 2
    qc = env[1].fetch_df("SELECT * FROM results.scr_qc")
    assert len(qc) == 4 and qc["size_factor"].between(0.3, 3).all()


def test_hgt_islands_finds_the_planted_island(env):
    out = _go(env, "SELECT * FROM cds", "hgt_islands",
              {"gene": "locus", "sequence": "sequence", "start": "start", "end": "end", "name": "name"}, save_as="hgt")
    s = out["summary"]
    assert s["islands"] >= 1
    isl = env[1].fetch_df("SELECT * FROM results.hgt_islands ORDER BY atypical_genes DESC")
    assert isl["start"].iloc[0] <= 200_000 and isl["end"].iloc[0] >= 207_000
    assert "intA" in isl["mobility_genes"].iloc[0]


def test_copy_number_calls_amplification_and_gene(env):
    out = _go(env, "SELECT * FROM segments", "copy_number",
              {"sample": "sample", "chrom": "chrom", "start": "start", "end": "end", "log2": "log2",
               "genes": ["GENEX", "GENEY"]}, save_as="cn", extra_sql={"genes": "SELECT * FROM genes"})
    g = env[1].fetch_df("SELECT * FROM results.cn_genes")
    call = g.set_index(["sample", "gene"])["call"]
    assert call[("s1", "GENEX")] == "amplification" and call[("s2", "GENEX")] == "neutral"
    assert call[("s3", "GENEY")] == "loss"


@pytest.mark.parametrize("template,sql,params,check", [
    ("pie", "SELECT * FROM taxa", {"category": "taxon", "value": "abundance", "facet": "site"},
     lambda s: s["largest_slice_per_facet"] == {"gut": "A", "skin": "E"}),
    ("genome_track", "SELECT * FROM segments WHERE sample = 's1'",
     {"chrom": "chrom", "start": "start", "end": "end", "y": "log2", "kind": "segments"},
     lambda s: s["kind"] == "segments" and s["chromosomes"] == ["1", "2"]),
])
def test_new_templates(env, template, sql, params, check):
    res = make_figure(*env, sql, template=template, params=params, request="test", formats=["png"])
    assert res["ok"], res.get("error")
    assert check(res["summary"])


def test_new_methods_declare_their_params():
    root = Path(__file__).parents[1] / "src/bioharness/stats/methods"
    for name in ["crispr_screen", "hgt_islands", "copy_number", "sc_qc", "sc_doublets", "sc_cluster"]:
        tree = ast.parse((root / f"{name}.py").read_text())
        names = {n.targets[0].id for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
        assert {"DESCRIPTION", "PARAMS", "REQUIRES"} <= names, name


# ------------------------------------------------------------------ real data (network, opt-in)
@pytest.mark.skipif(not os.environ.get("BIOHARNESS_TUTORIAL_NETWORK"),
                    reason="downloads public datasets; set BIOHARNESS_TUTORIAL_NETWORK=1 (optionally a list of ids)")
def test_tutorials_reproduce_on_real_data(tmp_path):
    v = os.environ["BIOHARNESS_TUTORIAL_NETWORK"]
    ids = None if v == "1" else [x.strip() for x in v.split(",")]
    bad = [r for r in verify(ids, tmp_path) if not r.ok]
    assert not bad, [(r.tutorial, r.step, r.detail[:300]) for r in bad]
