"""Tests for orchestrator.config: defaults, YAML merge, and error behavior."""
import pytest
import yaml

from orchestrator.config import DEFAULT_CONFIG, load_config


def test_load_config_defaults_returns_expected_keys():
    cfg = load_config()
    assert set(cfg.keys()) == set(DEFAULT_CONFIG.keys())
    assert set(cfg["models"].keys()) == {"cheap", "mid", "strong"}
    for tier in ("cheap", "mid", "strong"):
        assert set(cfg["models"][tier].keys()) == {
            "provider",
            "model",
            "max_tokens",
            "temperature",
        }
    assert set(cfg["routing"].keys()) == {
        "scouts",
        "analysts",
        "critics",
        "synthesizer",
        "gtm_translator",
        "evaluator",
    }
    assert set(cfg["retry"].keys()) == {"max_retries", "base_delay", "max_delay"}
    assert cfg["retry"]["max_retries"] == 3
    assert cfg["cost_tracking"] is True
    assert cfg["output_dir"] == "research-swarm/output"
    assert cfg["models"]["cheap"]["provider"] == "anthropic"
    assert cfg["models"]["cheap"]["model"] == "claude-haiku-5-5"
    assert cfg["models"]["mid"]["provider"] == "gemini"
    assert cfg["models"]["mid"]["model"] == "gemini-2.5-flash"
    assert cfg["models"]["strong"]["provider"] == "anthropic"
    assert cfg["models"]["strong"]["model"] == "claude-sonnet-5-5"
    assert cfg["prompt_cache"] is False
    assert cfg["routing"]["synthesizer"] == "strong"
    assert cfg["routing"]["evaluator"] == "mid"


def test_load_config_missing_file_returns_defaults(tmp_path):
    missing = tmp_path / "does-not-exist.yaml"
    cfg = load_config(str(missing))
    assert cfg == DEFAULT_CONFIG
    assert cfg["output_dir"] == "research-swarm/output"


def test_load_config_user_yaml_overrides_top_level(tmp_path):
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(
        "output_dir: custom/output\n"
        "cost_tracking: false\n",
        encoding="utf-8",
    )
    cfg = load_config(str(cfg_file))
    assert cfg["output_dir"] == "custom/output"
    assert cfg["cost_tracking"] is False
    # Untouched top-level keys still come from defaults.
    assert cfg["models"] == DEFAULT_CONFIG["models"]
    assert cfg["routing"] == DEFAULT_CONFIG["routing"]
    assert cfg["retry"] == DEFAULT_CONFIG["retry"]


def test_load_config_shallow_merge_replaces_whole_section(tmp_path):
    """User sections replace the default section wholesale (not a deep merge)."""
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(
        "retry:\n"
        "  max_retries: 5\n"
        "routing:\n"
        "  scouts: strong\n",
        encoding="utf-8",
    )
    cfg = load_config(str(cfg_file))
    assert cfg["retry"] == {"max_retries": 5}
    assert "base_delay" not in cfg["retry"]
    assert cfg["routing"] == {"scouts": "strong"}
    assert "analysts" not in cfg["routing"]
    # Sibling sections unaffected.
    assert cfg["models"] == DEFAULT_CONFIG["models"]


def test_load_config_invalid_yaml_raises_clear_error(tmp_path):
    cfg_file = tmp_path / "broken.yaml"
    cfg_file.write_text("models: [unclosed\n", encoding="utf-8")
    with pytest.raises(yaml.YAMLError) as excinfo:
        load_config(str(cfg_file))
    assert str(excinfo.value).strip()


def test_load_config_empty_file_returns_defaults(tmp_path):
    cfg_file = tmp_path / "empty.yaml"
    cfg_file.write_text("", encoding="utf-8")
    cfg = load_config(str(cfg_file))
    assert cfg == DEFAULT_CONFIG


def test_load_config_none_path_returns_defaults():
    assert load_config(None) == DEFAULT_CONFIG
