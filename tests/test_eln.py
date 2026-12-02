"""ELN connectors against their built-in mock servers (no accounts, no network).

Each mock serves the same made-up kinase screen in its vendor's format; CPD-002 is the planted most
potent compound, so every connector must keep the numbers intact on the way to SQL.
"""

import base64
import json
import urllib.parse

import pytest

from bioharness.cli import main
from bioharness.config import load_config
from bioharness.data.eln import api_types
from bioharness.data.eln.http import MockTransport, ReadOnlyClient, ReadOnlyViolation
from bioharness.data.eln.labarchives import sign
from bioharness.data.eln.openbis import dereference

ALL = {
    "elab": ("elabftw", {}),
    "rs": ("rspace", {}),
    "sci": ("scinote", {}),
    "lg": ("labguru", {"collections": ["cell_lines", "compounds"]}),
    "sig": ("signals", {}),
    "cdd": ("cdd_vault", {"vault_id": 1}),
    "la": ("labarchives", {}),
    "obis": ("openbis", {"sample_types": ["EXPERIMENTAL_STEP"]}),
}


@pytest.fixture(scope="module")
def eln_engine(tmp_path_factory):
    from bioharness.data.engine import DataEngine

    d = tmp_path_factory.mktemp("eln")
    srcs = [{"name": n, "type": t, "options": {"mock": True, **o}} for n, (t, o) in ALL.items()]
    import yaml

    (d / "harness.yaml").write_text(yaml.safe_dump({"sources": srcs}))
    return DataEngine(load_config(d / "harness.yaml"))


def q(engine, sql):
    return engine.con.execute(sql).fetchall()


def test_every_api_type_is_covered():
    assert set(api_types()) == {t for t, _ in ALL.values()}


def test_all_mocks_attach_without_errors(eln_engine):
    assert eln_engine.errors == {}
    for name in ALL:
        assert eln_engine.attached[name].views, name
        assert "read-only" in eln_engine.attached[name].note


@pytest.mark.parametrize("sql", [
    "SELECT field_compound FROM elab_experiments ORDER BY field_ic50 LIMIT 1",
    "SELECT field_compound FROM rs_documents WHERE field_ic50_nm IS NOT NULL ORDER BY field_ic50_nm LIMIT 1",
    "SELECT field_compound FROM sig_entities_experiment WHERE field_ic50_nm IS NOT NULL ORDER BY field_ic50_nm LIMIT 1",
    "SELECT field_compound FROM obis_samples WHERE field_ic50_nm IS NOT NULL ORDER BY field_ic50_nm LIMIT 1",
    # CDD: mean inhibition at 100 nM is highest for the most potent compound
    "SELECT molecule FROM cdd_protocol_rows WHERE concentration = 100 GROUP BY 1 ORDER BY avg(inhibition) DESC LIMIT 1",
])
def test_planted_most_potent_compound(eln_engine, sql):
    assert q(eln_engine, sql)[0][0] == "CPD-002"


def test_numeric_fields_are_numeric(eln_engine):
    types = dict(q(eln_engine, "SELECT column_name, data_type FROM information_schema.columns "
                               "WHERE table_name = 'elab_experiments'"))
    assert types["field_ic50"] == "DOUBLE"
    assert types["field_compound"] == "VARCHAR"


def test_html_is_stripped(eln_engine):
    body = q(eln_engine, "SELECT body_text FROM elab_experiments WHERE id = 101")[0][0]
    assert "<" not in body and "Plate 1" in body
    la = q(eln_engine, "SELECT text FROM la_entries WHERE part_type = 'text entry' AND page LIKE '%CPD-002 in A549'")
    assert la and "<" not in la[0][0]


def test_hierarchies_and_inventories(eln_engine):
    assert q(eln_engine, "SELECT count(*) FROM sci_tasks")[0][0] == 6
    assert q(eln_engine, "SELECT field_volume_ul FROM sci_inventory_items WHERE name LIKE 'CPD-002%'")[0][0] == 350
    assert q(eln_engine, "SELECT count(*) FROM la_pages WHERE path LIKE 'Cell viability/%'")[0][0] == 5
    assert q(eln_engine, "SELECT field_location FROM rs_samples WHERE name LIKE 'A549%'")[0][0].startswith("LN2")
    assert q(eln_engine, "SELECT count(*) FROM lg_compounds")[0][0] == 3
    # openBIS: type filter dropped the CHEMICAL object; dereferenced @id types/spaces
    assert q(eln_engine, "SELECT DISTINCT type, space FROM obis_samples") == [("EXPERIMENTAL_STEP", "LAB")]
    assert q(eln_engine, "SELECT count(DISTINCT type) FROM obis_experiments")[0][0] == 1


def test_cdd_long_and_wide_agree(eln_engine):
    long = q(eln_engine, "SELECT count(*) FROM cdd_protocol_data WHERE readout = '% Inhibition'")[0][0]
    wide = q(eln_engine, "SELECT count(*) FROM cdd_protocol_rows")[0][0]
    assert long == wide == 90
    assert q(eln_engine, "SELECT DISTINCT unit FROM cdd_protocol_data WHERE readout = 'Concentration'") == [("nM",)]


def test_views_are_read_only(eln_engine):
    with pytest.raises(Exception):
        eln_engine.query("DELETE FROM elab_experiments")


def test_client_refuses_writes():
    t = MockTransport(lambda *a: (200, {}))
    c = ReadOnlyClient("https://x.invalid", t, allow_post=("searchSamples",))
    for verb in ("put", "patch", "delete", "post"):
        with pytest.raises(ReadOnlyViolation):
            getattr(c, verb)
    with pytest.raises(ReadOnlyViolation):
        c.post_query("/rpc", {"method": "deleteSamples"}, method_name="deleteSamples")
    c.post_query("/rpc", {"method": "searchSamples"}, method_name="searchSamples")
    assert t.calls == [("POST", "/rpc")]


def test_errors_hide_secrets():
    c = ReadOnlyClient("https://x.invalid", MockTransport(lambda *a: (500, "boom")), params={"token": "SECRET"},
                       sleep=lambda s: None)
    with pytest.raises(Exception) as e:
        c.get("/api/v1/things")
    assert "SECRET" not in str(e.value)


def test_auth_is_sent(tmp_path, monkeypatch):
    """Without mock: true the connector reads the key from the environment and sends it."""
    from bioharness.config import Source
    from bioharness.data.eln.elabftw import ElabFTWConnector

    seen = {}
    monkeypatch.setenv("ELAB_KEY", "3-abc")
    src = Source(name="e", type="elabftw", options={"url": "https://eln.mylab.org", "api_key": "env:ELAB_KEY"})
    conn = ElabFTWConnector(src)
    conn.cache_dir = tmp_path

    def handler(method, path, q, headers, body):
        seen["auth"] = headers.get("authorization")
        return 200, []

    monkeypatch.setattr(conn, "client", lambda headers=None, **k: ReadOnlyClient(
        conn.base_url, MockTransport(handler), headers))
    tables, _ = conn.fetch()
    assert seen["auth"] == "3-abc"
    assert len(tables["experiments"]) == 0


def test_missing_key_is_reported(tmp_path):
    (tmp_path / "harness.yaml").write_text(
        "sources:\n  - name: e\n    type: elabftw\n    options: {url: 'https://x.invalid', api_key: 'env:NOPE_UNSET_1'}\n")
    from bioharness.data.engine import DataEngine

    eng = DataEngine(load_config(tmp_path / "harness.yaml"))
    assert "NOPE_UNSET_1" in eng.errors["e"]


def test_cache_and_stale_fallback(tmp_path):
    from bioharness.config import Source
    from bioharness.data.eln.signals import SignalsNotebookConnector

    conn = SignalsNotebookConnector(Source(name="s", type="signals", options={"mock": True, "refresh_minutes": 0}))
    conn.cache_dir = tmp_path
    paths, meta = conn.load()
    assert paths["entities_experiment"].exists()
    conn.fetch = lambda: (_ for _ in ()).throw(RuntimeError("offline"))
    paths2, meta2 = conn.load()
    assert paths2 == paths and "could not refresh" in meta2["notes"][0]
    fp = conn.fingerprint()
    assert fp["tables"]["entities_experiment"] == 6 and "api_key" not in json.dumps(fp)


def test_labarchives_signature_matches_published_example():
    sig = sign("0234wedkfjrtfd34er", "1234567890", "entry_attachment", "264433207000")
    assert urllib.parse.quote(sig, safe="") == (
        "mT7pS%2BKgqlNseR0bo4YLQOVIsgOugMWzlQGllInXS25Q7VpA6lRmL0nUq%2FUUdrlF%2BWV7POYE1vcwvN%2Fpnac7bw%3D%3D")
    assert base64.b64decode(sig)


def test_openbis_dereference():
    t = {"@id": 1, "code": "T"}
    out = dereference({"objects": [{"type": t}, {"type": 1}]})
    assert out["objects"][1]["type"]["code"] == "T"


def test_init_adds_eln_stub(tmp_path):
    assert main(["init", str(tmp_path), "--client", "none", "--eln", "elabftw", "--eln", "cdd_vault"]) == 0
    import yaml

    raw = yaml.safe_load((tmp_path / "harness.yaml").read_text())
    by = {s["name"]: s for s in raw["sources"]}
    assert by["elabftw"]["options"]["api_key"] == "env:ELABFTW_API_KEY"
    assert by["cdd_vault"]["options"]["vault_id"]
