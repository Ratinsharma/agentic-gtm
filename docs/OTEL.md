# OpenTelemetry GenAI spans

The `otel` extra (`pip install -e ".[otel]"`) emits spans. Without that extra
the same calls are a no-op and write nothing.

Semantic conventions for generative AI spans are still **Development**.
This repo sets the names below and does not invent a stable contract beyond them.

| Span name | When |
| --- | --- |
| `invoke_agent` | One agent draft run |
| `chat` | One writer call, one model call, or one `agentic-gtm ask` |
| `execute_tool` | One read-only tool call |

Attributes: `gen_ai.operation.name`, `gen_ai.provider.name`, `gen_ai.request.model`,
`gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`. Tool spans also set
`gen_ai.tool.name`.

Prospect text, objection text, page text, and draft text are not attributes.
`agentic_gtm.prospect.sha256`, `agentic_gtm.input.sha256`, and
`agentic_gtm.tool_args.sha256` are SHA-256 digests instead.

Spans are opt-in. A plain CLI run prints no span JSON. Set `AGTM_OTEL=1` to
write spans to stderr with the console exporter, or set
`OTEL_EXPORTER_OTLP_ENDPOINT` to send them over OTLP/HTTP. `AGTM_OTEL=0`
turns spans off even when an endpoint is set. Tests set that variable so the
suite does not print a span per call.
