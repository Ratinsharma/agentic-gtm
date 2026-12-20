"""Trace documents match docs/trace.schema.json. Writes stay inside the runs root."""

import json

import pytest

from orchestrator.agent.json_schema import SchemaError, validate
from orchestrator.agent.trace import new_trace, read_trace, schema_path, validate_trace, write_trace
from orchestrator.firewall import load_pack, sha256_text
from orchestrator.firewall.policy import evaluate_draft


def _receipt() -> dict[str, object]:
    pack = load_pack("fieldstone-demo")
    decision = evaluate_draft("Fieldstone Starter costs US$49 per user per month.", pack)
    return decision.receipts[0].to_dict()


def test_new_trace_defaults_validate_and_round_trip(tmp_path):
    document = new_trace("run-1", created_at="2026-12-20T12:00:00Z")
    validate_trace(document)
    assert document["cost"] == "unknown"
    assert document["approval_state"] == "not_queued"
    assert document["token_usage"]["input_tokens"] is None
    path = write_trace(document, tmp_path)
    assert path == tmp_path / "run-1" / "trace.json"
    assert path.read_text(encoding="utf-8").endswith("\n")
    assert read_trace(path)["run_id"] == "run-1"
    assert schema_path().is_file()


def test_trace_accepts_a_receipt_a_number_cost_and_model_ids(tmp_path):
    digest = sha256_text("page")
    document = new_trace(
        "demo.1",
        created_at="2026-12-20T12:00:00Z",
        approval_state="blocked",
        steps=[{"step_id": "s1", "name": "verify", "status": "done"}],
        tool_calls=[{"tool": "read_page", "status": "ok", "args_sha256": digest}],
        facts=[
            {
                "fact_id": "f1",
                "entity": "Northwind Robotics",
                "attribute": "headcount",
                "quote": "Northwind Robotics employs 48 people.",
                "quote_char_span": [0, 36],
                "source_url": "https://northwind.example/about",
                "source_sha256": digest,
                "injection_flagged": False,
            }
        ],
        drafts=[{"version": 1, "text": "Hello", "status": "BLOCKED"}],
        claims=[_receipt()],
        injection_events=[
            {
                "pattern_id": "html_comment",
                "start": 0,
                "end": 4,
                "excerpt": "<!--",
                "source": "https://northwind.example/about",
                "decoded_from": "none-used",
            }
        ],
        model_ids={"writer": "claude-sonnet-5-5"},
        token_usage={"input_tokens": 10, "output_tokens": 4, "cache_read_tokens": 0},
        cost=0,
    )
    path = write_trace(document, tmp_path)
    loaded = read_trace(path)
    assert loaded["claims"][0]["verdict"] == "SUPPORTED"
    assert loaded["cost"] == 0


def test_run_id_cannot_escape_the_runs_root(tmp_path):
    document = new_trace("ok", created_at="2026-12-20T12:00:00Z")
    for unsafe in ("../escape", "a/b", "..", "", "a" * 81):
        document["run_id"] = unsafe
        with pytest.raises((ValueError, SchemaError)):
            write_trace(document, tmp_path)
    assert not (tmp_path / "escape").exists()


def test_schema_rejects_bad_enums_bools_and_extra_keys():
    document = new_trace("run-1", created_at="2026-12-20T12:00:00Z")
    document["approval_state"] = "sent"
    with pytest.raises(SchemaError):
        validate_trace(document)

    document = new_trace("run-1", created_at="2026-12-20T12:00:00Z", cost=True)  # type: ignore[arg-type]
    with pytest.raises(SchemaError):
        validate_trace(document)

    document = new_trace(
        "run-1",
        created_at="2026-12-20T12:00:00Z",
        token_usage={"input_tokens": True, "output_tokens": 1},  # type: ignore[dict-item]
    )
    with pytest.raises(SchemaError):
        validate_trace(document)

    document = new_trace("run-1", created_at="2026-12-20T12:00:00Z")
    document["extra"] = 1
    with pytest.raises(SchemaError):
        validate_trace(document)

    with pytest.raises(TypeError):
        validate_trace([])  # type: ignore[arg-type]


def test_subset_validator_keywords():
    with pytest.raises(SchemaError):
        validate({}, {"$defs": []})
    with pytest.raises(SchemaError):
        validate({}, {"$ref": "receipt"})
    with pytest.raises(SchemaError):
        validate({}, {"$ref": "#/$defs/missing", "$defs": {}})
    with pytest.raises(SchemaError):
        validate(1, {"oneOf": []})
    with pytest.raises(SchemaError):
        validate(1, {"oneOf": ["nope", {"type": "string"}]})
    with pytest.raises(SchemaError):
        validate("abc", {"type": "string", "minLength": 4})
    with pytest.raises(SchemaError):
        validate("abcdef", {"type": "string", "maxLength": 2})
    with pytest.raises(SchemaError):
        validate(1, {"type": "number", "minimum": 3})
    with pytest.raises(SchemaError):
        validate(9, {"type": "number", "maximum": 3})
    with pytest.raises(SchemaError):
        validate(True, {"type": "integer"})
    with pytest.raises(SchemaError):
        validate([], {"type": "array", "minItems": 1})
    with pytest.raises(SchemaError):
        validate([1, 2], {"type": "array", "maxItems": 1, "items": {"type": "integer"}})
    with pytest.raises(SchemaError):
        validate({"n": "x"}, {"type": "object", "additionalProperties": {"type": "integer"}})
    with pytest.raises(SchemaError):
        validate({"a": 1}, {"type": "object", "required": "a"})
    with pytest.raises(SchemaError):
        validate({"a": 1}, {"type": "object", "properties": []})
    with pytest.raises(SchemaError):
        validate([1], {"type": "array", "items": []})
    with pytest.raises(SchemaError):
        validate(1, {"type": "widget"})
    validate({"a": 2}, {"type": "object", "additionalProperties": {"type": "integer"}})
    validate(None, {"oneOf": [{"type": "null"}, {"type": "string"}]})


def test_read_trace_rejects_a_non_object(tmp_path):
    path = tmp_path / "trace.json"
    path.write_text("[]\n", encoding="utf-8")
    with pytest.raises(ValueError):
        read_trace(path)
    path.write_text(json.dumps({"run_id": "x"}) + "\n", encoding="utf-8")
    with pytest.raises(SchemaError):
        read_trace(path)
