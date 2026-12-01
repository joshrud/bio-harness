"""The bundled real dataset (pasilla RNA-seq) works end to end: messy wide data, joins, templates."""

import sys

import pytest

from bioharness.cli import _exe, main
from bioharness.config import load_config
from bioharness.data.engine import DataEngine
from bioharness.examples import PASILLA_EXAMPLES
from bioharness.plot.service import make_figure
from bioharness.provenance.store import ProvenanceStore


@pytest.fixture(scope="module")
def pasilla(tmp_path_factory):
    d = tmp_path_factory.mktemp("pasilla")
    assert main(["demo", str(d), "--dataset", "pasilla", "--client", "none"]) == 0
    cfg = load_config(d / "harness.yaml")
    return cfg, DataEngine(cfg), ProvenanceStore(cfg.runs_dir)


def test_tables_and_shapes(pasilla):
    _, eng, _ = pasilla
    names = {t["name"] for t in eng.tables()}
    assert {"gene_counts", "sample_annotation", "deseq2_treated_vs_untreated"} <= names
    assert eng.fetch_df("SELECT count(*) n FROM gene_counts")["n"][0] == 14599
    # the published sample sheet keeps its quirks: spaces in names, numbers stored as text
    ann = eng.fetch_df('SELECT "total number of reads" r FROM sample_annotation WHERE file = \'treated2fb\'')
    assert ann["r"][0] == "12242535 (x2)"


def test_dictionary_examples_run(pasilla):
    _, eng, _ = pasilla
    ps = eng.fetch_df(PASILLA_EXAMPLES[0]["sql"])
    assert len(ps) == 7 and set(ps["condition"]) == {"treated", "untreated"}
    means = ps.groupby("condition")["log2_cpm"].mean()
    assert means["untreated"] - means["treated"] > 1.5  # pasilla is knocked down
    assert len(eng.fetch_df(PASILLA_EXAMPLES[1]["sql"])) > 7000


def test_volcano_and_pca_templates(pasilla):
    cfg, eng, store = pasilla
    r = make_figure(cfg, eng, store, PASILLA_EXAMPLES[1]["sql"], template="volcano",
                    params={"fc": "log2FoldChange", "p": "padj", "label": "gene_id"})
    assert r["ok"], r.get("error")
    pca_sql = PASILLA_EXAMPLES[0]["sql"].split(" SELECT ")[0] + (
        " SELECT l.sample, l.gene_id, a.condition, a.type, log2(1e6 * l.count / lib.lib_size + 1) AS log2_cpm "
        "FROM long l JOIN lib USING (sample) JOIN sample_annotation a ON a.file = l.sample || 'fb' "
        "WHERE l.gene_id IN (SELECT gene_id FROM deseq2_treated_vs_untreated WHERE baseMean > 100)"
    )
    r = make_figure(cfg, eng, store, pca_sql, template="pca",
                    params={"sample": "sample", "feature": "gene_id", "value": "log2_cpm", "hue": "condition", "style": "type"})
    assert r["ok"], r.get("error")


def test_statsmodels_available_in_sandbox(pasilla):
    cfg, eng, store = pasilla
    code = (
        "from statsmodels.stats.multitest import multipletests\n"
        "q = multipletests(df['pvalue'], method='fdr_bh')[1]\n"
        "summary['n_fdr_0.1'] = int((q < 0.1).sum())\n"
        "fig, ax = plt.subplots(); ax.hist(df['pvalue'], bins=40)\n"
    )
    r = make_figure(cfg, eng, store, "SELECT pvalue FROM deseq2_treated_vs_untreated WHERE pvalue IS NOT NULL", code=code)
    assert r["ok"], r.get("error")
    assert r["summary"]["n_fdr_0.1"] > 1000


def test_exe_uses_running_script_when_not_on_path(monkeypatch, tmp_path):
    script = tmp_path / "venv" / "bin" / "bioharness"
    script.parent.mkdir(parents=True)
    script.write_text("")
    monkeypatch.setattr("shutil.which", lambda _: None)
    monkeypatch.setattr(sys, "argv", [str(script)])
    assert _exe() == [str(script.resolve())]
    monkeypatch.setattr(sys, "argv", ["/usr/bin/python"])
    assert _exe()[0] == "uvx"
