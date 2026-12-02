"""The audit log: every tool call recorded, hash chain, users, filters, exports, CLI."""

import csv
import json
import multiprocessing as mp

import anyio
import pytest
from mcp.client.client import Client

from bioharness.audit import AuditLog, datasets_in_args, outcome_of, tables_in_sql
from bioharness.cli import main
from bioharness.servers import data_server, plot_server, provenance_server
from bioharness.servers.common import App

from .conftest import IL6_SQL


def _text(res):
    return "\n".join(c.text for c in res.content if c.type == "text")


@pytest.fixture()
def project(tmp_path):
    d = tmp_path / "proj"
    assert main(["demo", str(d), "--client", "none"]) == 0
    return d


def _entries(project):
    return list(AuditLog(project / "bioharness_audit").entries())


def test_every_tool_call_is_logged_with_outcome_data_and_run(project):
    app = App(project / "harness.yaml")

    async def go():
        async with Client(data_server.build(app)) as c:
            await c.call_tool("list_tables", {})
            await c.call_tool("run_query", {"sql": "SELECT treatment, count(*) FROM samples GROUP BY 1"})
            await c.call_tool("run_query", {"sql": "DELETE FROM samples"})
            await c.call_tool("run_query", {"sql": "SELECT nope FROM samples"})
            await c.call_tool("describe_table", {"table": "expression"})
        async with Client(plot_server.build(app)) as c:
            res = await c.call_tool("make_plot", {"sql": IL6_SQL, "template": "boxplot",
                                                   "params": {"x": "treatment", "y": "log2_cpm"}, "request": "audit me"})
            return _text(res).split("(run ", 1)[1].split(",", 1)[0]

    run_id = anyio.run(go)
    es = _entries(project)
    assert [e["tool"] for e in es] == ["list_tables", "run_query", "run_query", "run_query", "describe_table", "make_plot"]
    assert [e["seq"] for e in es] == list(range(1, 7))
    assert [e["outcome"] for e in es] == ["ok", "ok", "refused", "error", "ok", "ok"]
    assert "read-only" in es[2]["error"] and "nope" in es[3]["error"]
    assert es[1]["datasets"] == ["samples"] and es[4]["datasets"] == ["expression"]
    plot = es[5]
    assert plot["server"] == "bioharness-plot" and plot["run_ids"] == [run_id]
    assert plot["datasets"] == ["expression", "samples"] and plot["args"]["request"] == "audit me"
    assert plot["ts"].endswith("Z") and plot["duration_ms"] >= 0 and plot["user"]
    # the run folder records who made it, and the run listing shows it
    meta = json.loads((project / "bioharness_runs" / run_id / "meta.json").read_text())
    assert meta["user"] == plot["user"]
    assert AuditLog(project / "bioharness_audit").verify()["intact"]


def test_provenance_tools_search_export_and_verify(project):
    app = App(project / "harness.yaml")

    async def go():
        async with Client(data_server.build(app)) as c:
            await c.call_tool("run_query", {"sql": "SELECT count(*) FROM samples"})
            await c.call_tool("run_query", {"sql": "DROP TABLE samples"})
        async with Client(provenance_server.build(app)) as c:
            tools = {t.name for t in (await c.list_tools()).tools}
            assert {"audit_log", "export_audit_log", "verify_audit_log"} <= tools
            found = json.loads(_text(await c.call_tool("audit_log", {"since": "today", "outcome": "refused"})))
            assert found["matches"] == 1 and found["entries"][0]["args"]["sql"] == "DROP TABLE samples"
            assert json.loads(_text(await c.call_tool("audit_log", {"dataset": "samp"})))["matches"] == 2
            out = json.loads(_text(await c.call_tool("export_audit_log", {"format": "csv"})))
            assert out["log_intact"] and out["entries"] >= 3
            assert json.loads(_text(await c.call_tool("verify_audit_log", {})))["intact"]
            return out["exported"]

    path = anyio.run(go)
    rows = list(csv.DictReader(open(path)))
    assert rows[0]["tool"] == "run_query" and rows[0]["datasets"] == "samples"


def test_tampering_is_detected(tmp_path):
    log = AuditLog(tmp_path)
    for i in range(5):
        log.record(server="s", tool=f"t{i}", args={"i": i}, user="u", user_source="test")
    assert log.verify()["intact"]
    lines = log.path.read_text().splitlines()

    edited = json.loads(lines[2])
    edited["user"] = "someone-else"
    log.path.write_text("\n".join(lines[:2] + [json.dumps(edited)] + lines[3:]) + "\n")
    v = log.verify()
    assert not v["intact"] and v["problems"][0]["seq"] == 3 and "edited" in v["problems"][0]["problem"]

    log.path.write_text("\n".join(lines[:1] + lines[2:]) + "\n")  # a line removed
    v = log.verify()
    assert not v["intact"] and any("chain" in p["problem"] for p in v["problems"])


def test_keyed_chain_cannot_be_rebuilt_without_the_key(tmp_path):
    keyed = AuditLog(tmp_path, key="s3cret")
    keyed.record(server="s", tool="t", user="u", user_source="test")
    assert keyed.verify()["intact"] and keyed.verify()["keyed"]
    assert not AuditLog(tmp_path, key="").verify()["intact"]  # unkeyed recomputation doesn't match
    assert not AuditLog(tmp_path, key="guess").verify()["intact"]


def _hammer(path, n):
    log = AuditLog(path)
    for i in range(n):
        log.record(server="proc", tool="t", args={"i": i}, user="u", user_source="test")


def test_concurrent_writers_keep_one_unbroken_chain(tmp_path):
    ctx = mp.get_context("spawn")
    procs = [ctx.Process(target=_hammer, args=(tmp_path, 25)) for _ in range(4)]
    for p in procs:
        p.start()
    for p in procs:
        p.join(60)
    v = AuditLog(tmp_path).verify()
    assert v["entries"] == 100 and v["intact"], v["problems"]


def test_user_from_header_only_when_trusted(project, monkeypatch):
    from types import SimpleNamespace

    from bioharness.servers.common import AuditedServer

    app = App(project / "harness.yaml")
    srv = data_server.build(app)
    assert isinstance(srv, AuditedServer)

    class Ctx(SimpleNamespace):
        pass

    ctx = Ctx(headers={"x-bioharness-user": "dana@lab.org"}, request_context=None)

    async def call():
        # call the audited wrapper directly with a fake context carrying HTTP headers
        async def fake(self, name, arguments, context=None):
            from mcp.types import CallToolResult, TextContent

            return CallToolResult(content=[TextContent(type="text", text="fine")])

        monkeypatch.setattr("mcp.server.mcpserver.MCPServer.call_tool", fake)
        await srv.call_tool("list_tables", {}, ctx)

    monkeypatch.delenv("BIOHARNESS_TRUST_USER_HEADER", raising=False)
    anyio.run(call)
    monkeypatch.setenv("BIOHARNESS_TRUST_USER_HEADER", "1")
    anyio.run(call)
    untrusted, trusted = _entries(project)[-2:]
    assert untrusted["user"] != "dana@lab.org" and "claimed user dana@lab.org" in untrusted["client"]
    assert trusted["user"] == "dana@lab.org" and trusted["user_source"] == "header"


def test_cli_audit_lists_exports_verifies_and_logs_cli_commands(project, capsys):
    cfg = str(project / "harness.yaml")
    assert main(["runs", "--config", cfg]) == 0
    capsys.readouterr()
    assert main(["audit", "--config", cfg, "--since", "1h"]) == 0
    assert "cli.runs" in capsys.readouterr().out
    out = project / "audit.csv"
    assert main(["audit", "--config", cfg, "--export", str(out)]) == 0
    assert "runs" in out.read_text()
    assert main(["audit", "--config", cfg, "--verify"]) == 0
    assert main(["audit", "--config", cfg, "--since", "not a date"]) == 2


def test_audit_can_be_turned_off(project):
    p = project / "harness.yaml"
    p.write_text(p.read_text() + "\naudit: false\n")
    app = App(p)

    async def go():
        async with Client(data_server.build(app)) as c:
            await c.call_tool("list_tables", {})

    anyio.run(go)
    assert not (project / "bioharness_audit" / "audit.jsonl").exists()


def test_helpers():
    assert tables_in_sql('SELECT * FROM benchling.public.plasmid p JOIN results.de_x AS d ON true') == [
        "benchling.public.plasmid", "results.de_x"]
    assert datasets_in_args({"sql": "SELECT 1 FROM a", "extra_sql": {"sets": "SELECT * FROM b"}, "table": "c"}) == ["a", "b", "c"]
    assert outcome_of("Error: nope") == ("refused", "Error: nope")
    assert outcome_of("SQL error: x")[0] == "error" and outcome_of("fine") == ("ok", None)
    from bioharness.audit import _short

    assert len(_short("x" * 10000)) < 4100


def test_eln_syncs_are_logged_as_their_own_entries(tmp_path):
    import yaml

    (tmp_path / "harness.yaml").write_text(yaml.safe_dump(
        {"sources": [{"name": "elab", "type": "elabftw", "options": {"mock": True}}]}))
    app = App(tmp_path / "harness.yaml")

    async def go():
        async with Client(data_server.build(app)) as c:
            await c.call_tool("list_tables", {})
            await c.call_tool("list_tables", {})  # cached: no second sync

    anyio.run(go)
    es = _entries(tmp_path)
    assert [(e["server"], e["tool"]) for e in es] == [
        ("bioharness-data", "list_tables"), ("eln", "eln_sync"), ("bioharness-data", "list_tables")]
    sync = es[1]
    assert sync["args"]["type"] == "elabftw" and sync["args"]["mock"] is True
    assert "elab_experiments" in sync["datasets"] and sync["outcome"] == "ok"
    assert AuditLog(tmp_path / "bioharness_audit").verify()["intact"]
