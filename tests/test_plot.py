import json
import zipfile

import pytest

from bioharness.plot.sandbox import CodeRejected, check_custom_code, list_templates
from bioharness.plot.service import make_figure, requery

from .conftest import IL6_SQL

J = "FROM expression e JOIN samples s USING (sample_id)"
CASES = {
    "boxplot": (IL6_SQL, {"x": "treatment", "y": "log2_cpm"}),
    "bar": ("SELECT treatment, viability_pct FROM samples", {"x": "treatment", "y": "viability_pct"}),
    "line": ("SELECT * FROM dose_response", {"x": "concentration_um", "y": "viability_pct", "hue": "compound", "log_x": True}),
    "scatter": (
        f"SELECT s.sample_id, s.treatment, max(CASE WHEN gene='IL6' THEN log2_cpm END) il6, "
        f"max(CASE WHEN gene='TNF' THEN log2_cpm END) tnf {J} GROUP BY ALL",
        {"x": "il6", "y": "tnf", "hue": "treatment", "fit": True},
    ),
    "heatmap": (
        f"SELECT e.gene, s.sample_id, s.treatment, e.log2_cpm {J} WHERE gene IN ('IL6','TNF','CXCL8','GAPDH','MKI67')",
        {"row": "gene", "col": "sample_id", "value": "log2_cpm", "col_annotation": "treatment"},
    ),
    "volcano": ("SELECT * FROM de_results", {"fc": "log2_fold_change", "p": "padj", "label": "gene"}),
    "pca": (f"SELECT s.sample_id, s.treatment, e.gene, e.log2_cpm {J}", {"sample": "sample_id", "feature": "gene", "value": "log2_cpm", "hue": "treatment"}),
}


def test_every_template_has_a_case():
    from .test_domain_templates import CASES as DOMAIN_CASES

    assert set(list_templates()) == set(CASES) | {c[0] for c in DOMAIN_CASES}


@pytest.mark.parametrize("template", sorted(CASES))
def test_templates_render(cfg, engine, store, template):
    sql, params = CASES[template]
    r = make_figure(cfg, engine, store, sql, template=template, params=params, request=f"test {template}")
    assert r["ok"], r.get("error")
    assert r["summary"]["template"] == template
    for f in r["figures"].values():
        assert open(f, "rb").read(4) in (b"\x89PNG", b"<?xm")


def test_boxplot_summary_and_provenance(cfg, engine, store):
    r = make_figure(cfg, engine, store, IL6_SQL, template="boxplot", params={"x": "treatment", "y": "log2_cpm"},
                    request="boxplot of IL6 by treatment at 24h")
    s = r["summary"]
    assert s["n_per_group"] == {"drug_a": 6, "drug_b": 6, "vehicle": 6}
    assert s["test"]["name"] == "Kruskal-Wallis" and s["test"]["p"] < 0.01
    meta = store.get_run(r["run_id"])
    assert meta["request"] == "boxplot of IL6 by treatment at 24h"
    assert meta["sql"] == IL6_SQL and meta["rows"] == 18
    assert {"script.py", "data.parquet", "query.sql", "README.md", "requirements.txt", "figure.png"} <= set(meta["files"])
    assert "pandas" in meta["packages"]

    v = store.verify_run(r["run_id"])
    assert v["rerun_ok"] and v["stored_data_unchanged"]
    assert set(v["outputs"].values()) == {"identical"}, v

    z = store.export_run(r["run_id"])
    names = zipfile.ZipFile(z).namelist()
    assert f"{r['run_id']}/script.py" in names and f"{r['run_id']}/data.parquet" in names

    assert requery(cfg, engine, store, r["run_id"])["data_unchanged"]
    assert any(x["run_id"] == r["run_id"] for x in store.list_runs(contains="IL6 by treatment"))


def test_missing_values_are_reported(cfg, engine, store):
    r = make_figure(cfg, engine, store, "SELECT treatment, viability_pct FROM samples", template="bar",
                    params={"x": "treatment", "y": "viability_pct"})
    assert any("dropped 1 rows" in w for w in r["summary"]["warnings"])


def test_bad_column_fails_cleanly(cfg, engine, store):
    r = make_figure(cfg, engine, store, IL6_SQL, template="boxplot", params={"x": "trt", "y": "log2_cpm"})
    assert not r["ok"] and "Columns not in data" in r["error"]
    assert store.get_run(r["run_id"])["status"] == "failed"


def test_custom_code(cfg, engine, store):
    code = (
        "fig, ax = plt.subplots()\n"
        "for i, (k, g) in enumerate(df.groupby('compound')):\n"
        "    m = g.groupby('concentration_um').viability_pct.mean()\n"
        "    ax.plot(m.index, m.values, 'o-', color=palette[i], label=k)\n"
        "ax.set_xscale('log'); ax.legend()\n"
        "summary['compounds'] = int(df.compound.nunique())\n"
    )
    r = make_figure(cfg, engine, store, "SELECT * FROM dose_response", code=code)
    assert r["ok"], r.get("error")
    assert r["summary"]["compounds"] == 3


@pytest.mark.parametrize(
    "code",
    [
        "import os\nos.system('id')",
        "import subprocess",
        "from pathlib import Path",
        "open('/etc/passwd').read()",
        "df.to_csv('/tmp/x.csv')",
        "pd.read_csv('/etc/passwd')",
        "().__class__.__bases__",
        "eval('1')",
        "plt.savefig('/tmp/x.png')",
    ],
)
def test_custom_code_rejected(code):
    with pytest.raises(CodeRejected):
        check_custom_code(code)


def test_network_blocked_in_sandbox(cfg, engine, store, tmp_path):
    # bypass the static check to prove the runtime guard works too
    from bioharness.plot.sandbox import run_script

    (tmp_path / "script.py").write_text("import socket\nsocket.create_connection(('example.com', 80), timeout=2)\n")
    res = run_script(tmp_path, timeout_s=20)
    assert not res.ok
    assert any(k in res.stderr for k in ("network access is disabled", "Network is unreachable", "PermissionError", "gaierror"))


def test_template_script_is_standalone(cfg, engine, store, tmp_path):
    import subprocess
    import sys

    r = make_figure(cfg, engine, store, IL6_SQL, template="boxplot", params={"x": "treatment", "y": "log2_cpm"})
    run_dir = store.run_path(r["run_id"])
    for f in ("script.py", "data.parquet"):
        (tmp_path / f).write_bytes((run_dir / f).read_bytes())
    out = subprocess.run([sys.executable, "script.py"], cwd=tmp_path, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    script = (tmp_path / "script.py").read_text()
    assert "import bioharness" not in script and "from bioharness" not in script
    summary = json.loads(out.stdout.split("BIOHARNESS_SUMMARY ", 1)[1])
    assert summary["n_per_group"]["vehicle"] == 6
