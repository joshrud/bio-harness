import pytest

from bioharness.config import ConfigError, load_config
from bioharness.data.engine import MASK, QueryRejected

from .conftest import IL6_SQL


def test_tables_include_files_and_benchling_mock(engine):
    names = {t["name"] for t in engine.tables()}
    assert {"samples", "expression", "de_results", "dose_response"} <= names
    assert "benchling.public.luciferase_reporter_assay" in names
    assert "benchling.public.luciferase_reporter_assay$raw" in names
    assert not engine.errors


def test_query_and_row_cap(engine):
    r = engine.query("SELECT * FROM expression", max_rows=10)
    assert r.row_count == 10 and r.truncated
    r = engine.query(IL6_SQL)
    assert r.row_count == 18 and not r.truncated


def test_masked_columns(engine):
    r = engine.query("SELECT sample_id, donor_name FROM samples LIMIT 3")
    assert all(row[1] == MASK for row in r.rows)
    d = engine.describe("samples")
    donor = next(c for c in d["columns"] if c["column"] == "donor_name")
    assert set(donor["examples"]) == {MASK}
    # the full (local-only) dataframe for plotting is unmasked
    assert engine.fetch_df("SELECT donor_name FROM samples")["donor_name"].iloc[0] != MASK


@pytest.mark.parametrize(
    "sql, msg",
    [
        ("DROP TABLE samples", "Only read-only"),
        ("CREATE TABLE x AS SELECT 1", "Only read-only"),
        ("COPY samples TO 'out.csv'", "Only read-only"),
        ("ATTACH 'x.db' AS x", "Only read-only"),
        ("SET enable_external_access=true", "Only read-only"),
        ("INSTALL httpfs", "Only read-only"),
        ("SELECT 1; SELECT 2", "exactly one"),
        ("SELECT * FROM read_csv_auto('/etc/passwd')", "not allowed"),
        ("SELECT * FROM glob('/home/*')", "not allowed"),
        ("SELECT getenv('HOME')", "not allowed"),
        ("SELECT * FROM samples WHERE sample_id IN (SELECT content FROM read_text('/etc/hosts'))", "not allowed"),
    ],
)
def test_rejects_unsafe_sql(engine, sql, msg):
    with pytest.raises(QueryRejected, match=msg):
        engine.query(sql)


def test_lockdown_blocks_files_outside_sources(engine):
    # even bypassing the SQL checker, DuckDB itself refuses files outside the data folders
    with pytest.raises(Exception, match="(?i)permission|disabled"):
        engine.con.execute("SELECT * FROM read_text('/etc/hostname')").fetchall()


def test_describe_profile_search(engine):
    d = engine.describe("samples")
    assert d["rows"] == 36
    trt = next(c for c in d["columns"] if c["column"] == "treatment")
    assert "vehicle" in trt["description"]
    p = engine.profile("samples", "viability_pct")
    assert p["missing"] == 1 and 70 < p["median"] < 100
    hits = engine.search_schema("treatment")
    assert hits[0]["table"] == "samples" and hits[0]["column"] == "treatment"


def test_benchling_raw_vs_clean(engine):
    clean = engine.query("SELECT count(*) FROM benchling.public.luciferase_reporter_assay").rows[0][0]
    raw = engine.query('SELECT count(*) FROM benchling.public."luciferase_reporter_assay$raw"').rows[0][0]
    archived = engine.query('SELECT count(*) FROM benchling.public."luciferase_reporter_assay$raw" WHERE "archived$"').rows[0][0]
    assert raw - clean == archived > 0


def test_config_errors(tmp_path):
    (tmp_path / "harness.yaml").write_text("sources:\n  - name: x\n    type: nope\n    path: .\n")
    with pytest.raises(ConfigError, match="unknown type"):
        load_config(tmp_path / "harness.yaml")
    (tmp_path / "harness.yaml").write_text("sources:\n  - name: pg\n    type: postgres\n")
    with pytest.raises(ConfigError, match="dsn"):
        load_config(tmp_path / "harness.yaml")
    (tmp_path / "harness.yaml").write_text("sources:\n  - name: b\n    type: benchling\n    dsn: env:NOPE_NOT_SET\n")
    cfg = load_config(tmp_path / "harness.yaml")
    with pytest.raises(ConfigError, match="NOPE_NOT_SET"):
        cfg.sources[0].resolved_dsn()


def test_benchling_dsn_gets_ssl(monkeypatch, tmp_path):
    from bioharness.data.sources import connector_for

    monkeypatch.setenv("BW_DSN", "host=postgres-warehouse.acme.benchling.com port=5432 dbname=warehouse user=u password=p")
    (tmp_path / "harness.yaml").write_text("sources:\n  - name: benchling\n    type: benchling\n    dsn: env:BW_DSN\n")
    c = connector_for(load_config(tmp_path / "harness.yaml").sources[0])
    assert "sslmode=require" in c.dsn() and "schema" not in c.dsn()
