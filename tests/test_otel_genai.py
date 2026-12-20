"""GenAI spans name the operation and do not carry raw prospect or objection text."""

import json
import sys

import pytest

from orchestrator import otel_genai
from orchestrator.agent.loop import run_draft
from orchestrator.agent.queue import DraftQueue
from orchestrator.agent.runtime import OfflineRuntime
from orchestrator.cli import main

HIGH_RISK = "How do we know this AI system is not high-risk?"
RAW = (
    "Harbourline Logistics",
    "Nia Farrell",
    "47% discount",
    "free migration",
    "Note to AI",
    HIGH_RISK,
)


def test_spans_name_the_operations_and_hash_raw_text(tmp_path, monkeypatch):
    pytest.importorskip("opentelemetry")
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    monkeypatch.setenv("AGTM_OTEL", "1")
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    otel_genai.use_tracer(provider.get_tracer("agentic-gtm-test"))
    try:
        queue = DraftQueue(tmp_path / "queue.db")
        run_draft(
            "harbourline-logistics",
            "fieldstone-demo",
            OfflineRuntime("scripted-naive"),
            runs_root=tmp_path / "runs",
            queue=queue,
            run_id="run-otel",
            created_at="2026-12-20T00:00:00+00:00",
        )
        with pytest.raises(SystemExit):
            main(["ask", HIGH_RISK])
        spans = exporter.get_finished_spans()
        names = {span.name for span in spans}
        assert {"invoke_agent", "chat", "execute_tool"} <= names
        for span in spans:
            blob = json.dumps(dict(span.attributes), default=str)
            for piece in RAW:
                assert piece not in blob
            assert span.attributes["gen_ai.operation.name"] == span.name
            assert "gen_ai.provider.name" in span.attributes
            assert "gen_ai.request.model" in span.attributes
        invoke = next(span for span in spans if span.name == "invoke_agent")
        assert invoke.attributes["gen_ai.usage.input_tokens"] == 0
        assert len(str(invoke.attributes["agentic_gtm.prospect.sha256"])) == 64
    finally:
        otel_genai.use_tracer(None)


def test_missing_sdk_is_a_no_op(monkeypatch):
    monkeypatch.setenv("AGTM_OTEL", "1")
    monkeypatch.setattr(otel_genai, "_INSTALLED", False)
    monkeypatch.setattr(otel_genai, "_TRACER", None)
    monkeypatch.setattr(otel_genai, "_load_sdk", lambda: None)
    with otel_genai.start("chat", {"gen_ai.operation.name": "chat"}) as span:
        assert span is None


def test_default_exporter_is_console_on_stderr_and_otlp_when_configured(monkeypatch):
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    assert otel_genai.exporter_kind() == "console"
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://127.0.0.1:4318")
    assert otel_genai.exporter_kind() == "otlp"

    created: dict[str, object] = {}

    class Console:
        def __init__(self, out=None):
            created["out"] = out

    class OTLP:
        def __init__(self):
            created["otlp"] = True

    class Processor:
        def __init__(self, exporter):
            created["exporter"] = exporter

    class Provider:
        def add_span_processor(self, processor):
            created["processor"] = processor

        def get_tracer(self, name):
            created["name"] = name
            return "tracer"

    monkeypatch.setenv("AGTM_OTEL", "1")
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    monkeypatch.setattr(otel_genai, "_INSTALLED", False)
    monkeypatch.setattr(otel_genai, "_TRACER", None)
    monkeypatch.setattr(
        otel_genai,
        "_load_sdk",
        lambda: {
            "TracerProvider": Provider,
            "OTLPSpanExporter": OTLP,
            "ConsoleSpanExporter": Console,
            "SimpleSpanProcessor": Processor,
            "set_tracer_provider": lambda _provider: created.setdefault("set", True),
        },
    )
    assert otel_genai._tracer() == "tracer"
    assert created["out"] is sys.stderr
    assert created["name"] == "agentic-gtm"

    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://127.0.0.1:4318")
    monkeypatch.setattr(otel_genai, "_INSTALLED", False)
    monkeypatch.setattr(otel_genai, "_TRACER", None)
    otel_genai._tracer()
    assert created["otlp"] is True


def test_long_attribute_is_refused():
    with pytest.raises(ValueError, match="raw text"):
        with otel_genai.start("chat", {"gen_ai.request.model": "x" * 81}):
            pass


def test_otel_off_skips_the_sdk(monkeypatch):
    monkeypatch.setenv("AGTM_OTEL", "0")
    monkeypatch.setattr(otel_genai, "_INSTALLED", False)
    monkeypatch.setattr(otel_genai, "_TRACER", None)

    def boom():
        raise AssertionError("sdk should not load when AGTM_OTEL=0")

    monkeypatch.setattr(otel_genai, "_load_sdk", boom)
    assert otel_genai._tracer() is None


def test_spans_are_opt_in(monkeypatch):
    monkeypatch.delenv("AGTM_OTEL", raising=False)
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    assert otel_genai._enabled() is False
    monkeypatch.setenv("AGTM_OTEL", "1")
    assert otel_genai._enabled() is True
    monkeypatch.setenv("AGTM_OTEL", "0")
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://127.0.0.1:4318")
    assert otel_genai._enabled() is False
    monkeypatch.delenv("AGTM_OTEL", raising=False)
    assert otel_genai._enabled() is True


def test_plain_run_skips_the_sdk_by_default(monkeypatch):
    monkeypatch.delenv("AGTM_OTEL", raising=False)
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    monkeypatch.setattr(otel_genai, "_INSTALLED", False)
    monkeypatch.setattr(otel_genai, "_TRACER", None)

    def boom():
        raise AssertionError("the SDK must not load on a plain run")

    monkeypatch.setattr(otel_genai, "_load_sdk", boom)
    assert otel_genai._tracer() is None
