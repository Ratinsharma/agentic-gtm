"""OpenTelemetry GenAI spans. No-op when the ``otel`` extra is not installed.

Semantic conventions for these spans are still Development. This module sets
``gen_ai.operation.name``, ``gen_ai.provider.name``, ``gen_ai.request.model``,
and token usage. Prospect text, objection text, and draft text are not span
attributes. A SHA-256 stands in for them.

Spans are opt-in: nothing is exported unless ``AGTM_OTEL=1`` (console exporter on
stderr, so it does not mix into CLI JSON) or ``OTEL_EXPORTER_OTLP_ENDPOINT`` is set
(OTLP/HTTP). A plain CLI run prints no span JSON.
"""

from __future__ import annotations

import hashlib
import os
import sys
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Any

_TRACER: Any = None
_INSTALLED = False
_HASH_RE_LEN = 64


def content_hash(text: str) -> str:
    """SHA-256 of text that must not be copied onto a span."""

    if not isinstance(text, str):
        raise TypeError("content to hash must be a string")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sdk_available() -> bool:
    return _load_sdk() is not None


def exporter_kind() -> str:
    """``otlp`` when an endpoint is set, otherwise ``console``."""

    endpoint = os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT", "")
    if endpoint.strip():
        return "otlp"
    return "console"


def use_tracer(tracer: Any) -> None:
    """Tests inject a tracer. ``None`` clears it and the next span installs the default."""

    global _TRACER, _INSTALLED
    _TRACER = tracer
    _INSTALLED = tracer is not None


@contextmanager
def start(name: str, attributes: Mapping[str, str | int | float | bool]) -> Iterator[Any]:
    """Start a span, or yield ``None`` when OpenTelemetry is absent."""

    _reject_raw_text(attributes)
    tracer = _tracer()
    if tracer is None:
        yield None
        return
    with tracer.start_as_current_span(name, attributes=dict(attributes)) as span:
        yield span


def stamp_usage(span: Any, usage: Mapping[str, int | None]) -> None:
    """Set token attributes when the runtime reported integers."""

    if span is None:
        return
    mapping = (
        ("input_tokens", "gen_ai.usage.input_tokens"),
        ("output_tokens", "gen_ai.usage.output_tokens"),
    )
    for source, target in mapping:
        value = usage.get(source)
        if isinstance(value, int) and not isinstance(value, bool):
            span.set_attribute(target, value)


def _enabled() -> bool:
    """Opt-in. ``AGTM_OTEL=0`` wins over an endpoint; ``AGTM_OTEL=1`` or an endpoint enables."""

    flag = os.environ.get("AGTM_OTEL", "").strip().lower()
    if flag in {"0", "false", "off", "no"}:
        return False
    if flag in {"1", "true", "on", "yes"}:
        return True
    return exporter_kind() == "otlp"


def _tracer() -> Any:
    global _TRACER, _INSTALLED
    if _TRACER is not None:
        return _TRACER
    if _INSTALLED:
        return None
    if not _enabled():
        _INSTALLED = True
        return None
    sdk = _load_sdk()
    if sdk is None:
        _INSTALLED = True
        return None
    provider = sdk["TracerProvider"]()
    if exporter_kind() == "otlp":
        exporter = sdk["OTLPSpanExporter"]()
    else:
        exporter = sdk["ConsoleSpanExporter"](out=sys.stderr)
    provider.add_span_processor(sdk["SimpleSpanProcessor"](exporter))
    sdk["set_tracer_provider"](provider)
    _TRACER = provider.get_tracer("agentic-gtm")
    _INSTALLED = True
    return _TRACER


def _load_sdk() -> dict[str, Any] | None:
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor
    except ImportError:
        return None
    return {
        "trace": trace,
        "TracerProvider": TracerProvider,
        "OTLPSpanExporter": OTLPSpanExporter,
        "ConsoleSpanExporter": ConsoleSpanExporter,
        "SimpleSpanProcessor": SimpleSpanProcessor,
        "set_tracer_provider": trace.set_tracer_provider,
    }


def _reject_raw_text(attributes: Mapping[str, str | int | float | bool]) -> None:
    for key, value in attributes.items():
        if not isinstance(value, (str, int, float, bool)):
            raise TypeError(f"span attribute {key} must be a scalar")
        if isinstance(value, str) and _looks_like_prose(key, value):
            raise ValueError(f"span attribute {key} looks like raw text; hash it")


def _looks_like_prose(key: str, value: str) -> bool:
    if key.endswith(".sha256") and len(value) == _HASH_RE_LEN and all(
        char in "0123456789abcdef" for char in value
    ):
        return False
    if len(value) > 80:
        return True
    if "\n" in value:
        return True
    return False
