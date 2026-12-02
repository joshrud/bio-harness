import json
import shutil
from importlib import resources

import yaml

from bioharness.cli import main


def test_init_on_user_folder(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    src = resources.files("bioharness") / "demo" / "data"
    for name in ("samples.csv", "expression.csv"):
        (data / name).write_text((src / name).read_text())
    # an existing opencode.json must be merged, not clobbered
    (tmp_path / "opencode.json").write_text(json.dumps({"model": "anthropic/some-model", "mcp": {"servers": {"other": {"type": "local", "command": ["x"]}}}}))

    assert main(["init", str(tmp_path), "--client", "all", "--benchling-tenant", "acme"]) == 0

    cfg = yaml.safe_load((tmp_path / "harness.yaml").read_text())
    assert [s["name"] for s in cfg["sources"]] == ["data"]
    assert "samples" in cfg["dictionary"]["tables"]
    assert "treatment" in cfg["dictionary"]["tables"]["samples"]["columns"]

    oc = json.loads((tmp_path / "opencode.json").read_text())
    assert oc["model"] == "anthropic/some-model"
    servers = oc["mcp"]["servers"]
    assert {"other", "bioharness-data", "bioharness-plot", "bioharness-provenance", "benchling"} <= set(servers)
    assert servers["bioharness-data"]["type"] == "local"
    assert servers["bioharness-data"]["command"][-2:] == ["--config", str(tmp_path / "harness.yaml")]
    assert servers["benchling"]["url"] == "https://acme.mcp.benchling.com/mcp"
    assert oc["default_agent"] == "bio-analyst"

    agent = (tmp_path / ".opencode" / "agents" / "bio-analyst.md").read_text()
    assert agent.startswith("---") and "mode: primary" in agent

    mcpjson = json.loads((tmp_path / ".mcp.json").read_text())
    assert set(mcpjson["mcpServers"]) == {"bioharness-data", "bioharness-plot", "bioharness-stats", "bioharness-provenance"}

    assert main(["check", "--config", str(tmp_path / "harness.yaml")]) == 0


def test_init_benchling_warehouse_source(tmp_path):
    assert main(["init", str(tmp_path), "--client", "none", "--benchling-dsn-env", "BENCHLING_WAREHOUSE_DSN"]) == 0
    cfg = yaml.safe_load((tmp_path / "harness.yaml").read_text())
    assert cfg["sources"] == [{"name": "benchling", "type": "benchling", "dsn": "env:BENCHLING_WAREHOUSE_DSN"}]


def test_init_adds_public_servers(tmp_path):
    import json

    assert main(["init", str(tmp_path), "--client", "all", "--add", "gget", "--add", "biomcp"]) == 0
    mcp = json.loads((tmp_path / ".mcp.json").read_text())["mcpServers"]
    assert mcp["gget"] == {"command": "uvx", "args": ["gget-mcp", "stdio"]}
    oc = json.loads((tmp_path / "opencode.json").read_text())["mcp"]["servers"]
    assert oc["biomcp"]["command"][:2] == ["uvx", "--from"] and "bioharness-stats" in oc
