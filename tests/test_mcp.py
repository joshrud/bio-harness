"""Drive the three MCP servers through a real MCP client (in-memory transport)."""

import anyio
import pytest
from mcp.client.client import Client

from bioharness.servers import data_server, plot_server, provenance_server
from bioharness.servers.common import App

from .conftest import IL6_SQL


def _text(res):
    return "\n".join(c.text for c in res.content if c.type == "text")


def run(coro):
    return anyio.run(lambda: coro)


@pytest.fixture(scope="module")
def app(demo_dir):
    return App(demo_dir / "harness.yaml")


def test_data_server(app):
    async def go():
        async with Client(data_server.build(app)) as c:
            tools = {t.name for t in (await c.list_tools()).tools}
            assert tools == {"list_tables", "get_data_dictionary", "describe_table", "sample_rows",
                             "column_profile", "search_schema", "run_query"}
            assert "benchling.public.plasmid" in _text(await c.call_tool("list_tables", {}))
            assert "padj" in _text(await c.call_tool("get_data_dictionary", {}))
            out = _text(await c.call_tool("run_query", {"sql": "SELECT treatment, count(*) n FROM samples GROUP BY 1 ORDER BY 1"}))
            assert "| drug_a | 12 |" in out
            assert _text(await c.call_tool("run_query", {"sql": "DELETE FROM samples"})).startswith("Error:")
            assert "SQL error" in _text(await c.call_tool("run_query", {"sql": "SELECT nope FROM samples"}))

    anyio.run(go)


def test_plot_and_provenance_servers(app):
    async def go():
        async with Client(plot_server.build(app)) as c:
            assert "volcano" in _text(await c.call_tool("list_plot_templates", {}))
            res = await c.call_tool("make_plot", {
                "sql": IL6_SQL, "template": "boxplot", "params": {"x": "treatment", "y": "log2_cpm"},
                "request": "IL6 boxplot via MCP",
            })
            txt = _text(res)
            assert "Figure saved" in txt and '"vehicle": 6' in txt
            assert any(c_.type == "image" for c_ in res.content)
            run_id = txt.split("(run ", 1)[1].split(",", 1)[0]
            bad = await c.call_tool("make_custom_plot", {"sql": "SELECT 1 AS x", "code": "import os"})
            assert "not allowed" in _text(bad)
        async with Client(provenance_server.build(app)) as c:
            assert run_id in _text(await c.call_tool("list_runs", {"contains": "via MCP"}))
            got = _text(await c.call_tool("get_run", {"run_id": run_id, "include_script": True}))
            assert "IL6 boxplot via MCP" in got and "def plot(" in got
            assert '"rerun_ok": true' in _text(await c.call_tool("verify_run", {"run_id": run_id}))
            assert '"data_unchanged": true' in _text(await c.call_tool("check_data_drift", {"run_id": run_id}))
            assert ".zip" in _text(await c.call_tool("export_run", {"run_id": run_id}))
            assert "Invalid run id" in _text(await c.call_tool("get_run", {"run_id": "../../etc"}))

    anyio.run(go)
