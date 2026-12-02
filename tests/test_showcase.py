"""The showcase demo builds, every table loads, and the planted signals come out of the real tools."""

import pytest

from bioharness.cli import main
from bioharness.config import load_config
from bioharness.data.engine import DataEngine
from bioharness.plot.service import make_figure
from bioharness.provenance.store import ProvenanceStore
from bioharness.stats.service import run_analysis


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    d = tmp_path_factory.mktemp("showcase")
    assert main(["demo", str(d), "--dataset", "showcase", "--client", "claude-code"]) == 0
    assert (d / ".claude" / "skills" / "clinical-trials" / "SKILL.md").exists()
    cfg = load_config(d / "harness.yaml")
    return cfg, DataEngine(cfg), ProvenanceStore(cfg.runs_dir)


def an(env, sql, method, **params):
    cfg, eng, store = env
    res = run_analysis(cfg, eng, store, sql, method, params, request=f"showcase {method}")
    assert res["ok"], res.get("error")
    return res["summary"]


def test_tables_and_dictionary(env):
    cfg, eng, _ = env
    names = {t["name"] for t in eng.tables()}
    assert set(cfg.dictionary["tables"]) <= names


def test_clinical(env):
    s = an(env, "SELECT t.AVAL, t.CNSR, s.ARM FROM adtte t JOIN adsl s USING (USUBJID) WHERE PARAMCD = 'OS'",
           "survival", time="AVAL", censor="CNSR", group="ARM", group_order=["Placebo", "Drug X"])
    assert s["logrank"]["p"] < 0.05 and s["cox"][0]["hazard_ratio"] < 0.8
    s = an(env, "SELECT arm, best_response IN ('CR','PR') AS responder FROM tumor_response", "contingency",
           row="arm", col="responder")
    assert s["result"]["p"] < 0.001


def test_omics(env):
    sql = ("SELECT \"Gene names\" AS gene, replace(name, 'LFQ intensity ', '') AS sample, value, s.condition "
           "FROM (UNPIVOT proteomics_lfq ON COLUMNS('LFQ intensity .*') INTO NAME name VALUE value) "
           "JOIN proteomics_samples s ON s.sample = replace(name, 'LFQ intensity ', '')")
    s = an(env, sql, "differential_features", feature="gene", sample="sample", value="value", group="condition",
           case="treated", control="ctrl")
    assert s["method"] == "moderated_t" and 15 <= s["significant_padj_0.05"] <= 30
    s = an(env, "SELECT m.file, m.taxon, m.relative_abundance, g.\"group\" FROM metaphlan_profiles m "
                "JOIN microbiome_samples g USING (file) WHERE m.rank = 'species'", "diversity",
           sample="file", taxon="taxon", count="relative_abundance", group="group")
    assert s["permanova"]["p"] < 0.05


def test_assays(env):
    s = an(env, "SELECT r.value AS od, m.nominal_pg_ml, m.sample_id FROM il6_elisa_plate_read r "
                "JOIN il6_elisa_plate_map m USING (well) WHERE m.type != 'blank'", "standard_curve",
           signal="od", concentration="nominal_pg_ml", sample="sample_id")
    assert s["fit"][0]["r_squared"] > 0.99 and s["unknowns_out_of_range"] <= 2
    s = an(env, "SELECT * FROM viability_dose_response", "dose_response", dose="conc_uM", response="viability_pct", group="compound")
    fits = {f["group"]: f for f in s["fits"]}
    assert 0.04 < fits["CPD-101"]["ec50"] < 0.16 and 3 < fits["CPD-103"]["ec50"] < 12
    s = an(env, "SELECT * FROM qpcr_ct", "qpcr_ddct", sample="sample", target="target", ct="ct", group="treatment",
           reference_genes=["GAPDH"], control="vehicle")
    assert s["targets"] == ["CXCL10"]
    s = an(env, "SELECT * FROM pk_concentrations", "pk_nca", subject="subject", time="time_h", conc="conc_ng_ml",
           dose="dose_mg", group="dose_mg")
    assert s["subjects"] == 18 and 0.8 < s["dose_proportionality"]["power_model_slope"] < 1.3


@pytest.mark.parametrize("template,sql,params", [
    ("manhattan", "SELECT * FROM ldl_gwas_sumstats", {"chrom": "CHR", "pos": "BP", "p": "P", "label": "SNP"}),
    ("oncoprint", "SELECT * FROM tumors", {"sample": "Tumor_Sample_Barcode", "gene": "Hugo_Symbol",
                                           "alteration": "Variant_Classification"}),
    ("embedding", "SELECT * FROM pbmc_scrna_obs", {"x": "UMAP_1", "y": "UMAP_2", "color": "cell_type"}),
    ("density2d", "SELECT * FROM fcs_events WHERE CD3 > 1000", {"x": "CD4", "y": "CD8", "facet": "file"}),
    ("plate_heatmap", "SELECT * FROM il6_elisa_plate_read", {"value": "value", "well": "well"}),
])
def test_figures(env, template, sql, params):
    cfg, eng, store = env
    res = make_figure(cfg, eng, store, sql, template=template, params=params, request=f"showcase {template}")
    assert res["ok"], res.get("error")
    if template == "manhattan":
        assert res["summary"]["independent_loci_1mb"] == 3
