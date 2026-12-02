import yaml

from bioharness.cli import main
from bioharness.integrations.librechat import MARKER, build


def test_cloud_and_self_hosted_specs():
    cfg = build(["anthropic/claude-sonnet-5-5", "openrouter/meta-llama/llama-4-maverick", "qwen3:14b"],
                llm_url="http://ollama:11434/v1/", llm_key_env="LAB_KEY")
    specs = cfg["modelSpecs"]["list"]
    assert cfg["modelSpecs"]["enforce"] is True  # everyone picks from the admin's list
    assert [s["preset"]["endpoint"] for s in specs] == ["anthropic", "OpenRouter", "Self-hosted"]
    assert [s["preset"]["model"] for s in specs] == ["claude-sonnet-5-5", "meta-llama/llama-4-maverick", "qwen3:14b"]
    assert [s["default"] for s in specs] == [True, False, False]
    for s in specs:
        assert s["mcpServers"] == ["bioharness-data", "bioharness-plot", "bioharness-stats", "bioharness-provenance"]
        assert "careful biological data analyst" in s["preset"]["promptPrefix"]
        assert not s["preset"]["promptPrefix"].startswith("---")  # opencode front matter stripped
    custom = {e["name"]: e for e in cfg["endpoints"]["custom"]}
    assert custom["Self-hosted"]["baseURL"] == "http://ollama:11434/v1"
    assert custom["Self-hosted"]["apiKey"] == "${LAB_KEY}"
    assert custom["OpenRouter"]["apiKey"] == "${OPENROUTER_API_KEY}"
    assert cfg["mcpServers"]["bioharness-plot"]["url"] == "http://bioharness-plot:8000/mcp"
    assert cfg["mcpServers"]["bioharness-data"]["headers"]["X-Bioharness-User"] == "{{LIBRECHAT_USER_EMAIL}}"
    assert sorted(cfg["mcpSettings"]["allowedDomains"]) == [
        "bioharness-data", "bioharness-plot", "bioharness-provenance", "bioharness-stats"]


def test_bad_models_are_reported():
    import pytest

    with pytest.raises(ValueError, match="BIOHARNESS_LLM_URL"):
        build(["local/qwen3:8b"])
    with pytest.raises(ValueError, match="provider/model"):
        build(["claude"])
    with pytest.raises(ValueError, match="isn't wired"):
        build(["madeup/model"])
    with pytest.raises(ValueError, match="no models"):
        build([])


def test_cli_writes_and_keeps_hand_edits(tmp_path, monkeypatch):
    out = tmp_path / "librechat.yaml"
    monkeypatch.setenv("BIOHARNESS_MODELS", "anthropic/claude-sonnet-5-5, openai/gpt-5")
    assert main(["librechat-config", "--out", str(out)]) == 0
    text = out.read_text()
    assert text.startswith(MARKER)
    cfg = yaml.safe_load(text)
    assert len(cfg["modelSpecs"]["list"]) == 2 and cfg["version"]

    out.write_text("version: 1.3.19\n# my own config\n")  # hand-edited: kept
    assert main(["librechat-config", "--out", str(out)]) == 0
    assert "my own config" in out.read_text()
    assert main(["librechat-config", "--out", str(out), "--force"]) == 0
    assert out.read_text().startswith(MARKER)

    monkeypatch.delenv("BIOHARNESS_MODELS")
    monkeypatch.delenv("BIOHARNESS_MODEL", raising=False)
    assert main(["librechat-config"]) == 2
