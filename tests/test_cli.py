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


def test_model_cloud_and_self_hosted(tmp_path, capsys):
    import json

    assert main(["init", str(tmp_path), "--client", "opencode", "--model", "qwen3:14b",
                 "--llm-url", "http://ollama:11434/v1/", "--llm-context", "32768"]) == 0
    oc = json.loads((tmp_path / "opencode.json").read_text())
    assert oc["model"] == oc["small_model"] == "local/qwen3:14b"
    local = oc["provider"]["local"]
    assert local["npm"] == "@ai-sdk/openai-compatible"
    assert local["options"]["baseURL"] == "http://ollama:11434/v1"
    assert local["models"]["qwen3:14b"]["limit"]["context"] == 32768
    assert "bioharness-data" in oc["mcp"]["servers"]  # the model flags don't disturb the servers

    # switching to a cloud model drops the self-hosted small model and keeps everything else
    assert main(["model", "--dir", str(tmp_path), "anthropic/claude-sonnet-5-5", "--key-env", "UNUSED"]) == 0
    oc = json.loads((tmp_path / "opencode.json").read_text())
    assert oc["model"] == "anthropic/claude-sonnet-5-5" and "small_model" not in oc
    assert "bioharness-data" in oc["mcp"]["servers"]

    assert main(["model", "--dir", str(tmp_path), "claude"]) == 2  # cloud models need provider/model
    assert main(["model", "--dir", str(tmp_path), "qwen3:8b", "--url", "http://h:8000/v1", "--key-env", "VLLM_KEY"]) == 0
    oc = json.loads((tmp_path / "opencode.json").read_text())
    assert oc["provider"]["local"]["options"]["apiKey"] == "{env:VLLM_KEY}"
    assert set(oc["provider"]["local"]["models"]) == {"qwen3:14b", "qwen3:8b"}

    capsys.readouterr()
    assert main(["model", "--list"]) == 0
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().out


def test_model_status_reports_keys():
    from bioharness.models import describe

    assert "Anthropic" in describe("anthropic/x", {"ANTHROPIC_API_KEY": "k"})
    assert "none" in describe(None, {})
