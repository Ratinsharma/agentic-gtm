"""In-memory MCP client. Tools are read-only and match the copilot."""

import json
import uuid
from unittest.mock import patch

import pytest

from orchestrator.mcp_server import assert_loopback, build_server, main
from orchestrator.objection_copilot import ObjectionCopilot
from orchestrator.objection_copilot.schemas import ObjectionInput, ObjectionRequest

FIXTURES = (
    "How do we know this AI system is not high-risk?",
    "We need to wait until the EU AI Act is fully enforceable",
    "What are the penalties and can we be fined 7% of turnover",
    "What must we do as a deployer once we go live",
    "Tell me about security",
)
FIXED = uuid.UUID("12345678123456781234567812345678")
RULE = "Return cards verbatim. Never paraphrase legal claims. If the result says clarify, ask the user."


def _text(result) -> str:
    content = result.content
    first = content[0]
    if hasattr(first, "text"):
        return str(first.text)
    return str(first["text"])


async def test_tool_list_is_read_only_and_has_no_write_tools():
    from mcp import Client

    server = build_server()
    async with Client(server) as client:
        listed = await client.list_tools()
    names = sorted(tool.name for tool in listed.tools)
    assert names == [
        "check_claims",
        "explain_score",
        "get_card",
        "list_categories",
        "route_objection",
    ]
    for tool in listed.tools:
        assert RULE in (tool.description or "")
        annotations = tool.annotations
        assert annotations is not None
        assert annotations.read_only_hint is True
        assert annotations.destructive_hint is False
        assert annotations.open_world_hint is False
        lowered = tool.name.lower()
        for banned in ("send", "approve", "create", "update", "delete", "write"):
            assert banned not in lowered


async def test_route_objection_matches_copilot_json_for_five_fixtures():
    from mcp import Client

    copilot = ObjectionCopilot()
    server = build_server()
    async with Client(server) as client:
        with patch("orchestrator.objection_copilot.service.uuid.uuid4", return_value=FIXED):
            for text in FIXTURES:
                request = ObjectionRequest(objection=ObjectionInput(text=text, channel="both"))
                direct = copilot.respond(request).model_dump(mode="json")
                result = await client.call_tool("route_objection", {"text": text, "channel": "both"})
                via_tool = json.loads(_text(result))
                assert via_tool == direct
                if text == "Tell me about security":
                    assert via_tool["sources"] == []
                    assert via_tool["classification"]["match_method"] == "clarify"


async def test_get_card_is_verbatim_and_explain_score_does_not_invent():
    from mcp import Client

    copilot = ObjectionCopilot()
    card = copilot.cards_by_id["2.1"]
    server = build_server()
    async with Client(server) as client:
        payload = json.loads(_text(await client.call_tool("get_card", {"objection_id": "2.1"})))
        assert payload["spoken"] == card.spoken
        assert payload["written"] == card.written
        assert payload["claims"] == list(card.claims)
        assert payload["counsel_status"] == "pending"
        missing = json.loads(_text(await client.call_tool("get_card", {"objection_id": "9.9"})))
        assert "spoken" not in missing
        categories = json.loads(_text(await client.call_tool("list_categories", {})))
        assert categories["categories"] == copilot.catalog()
        unexplained = json.loads(
            _text(await client.call_tool("explain_score", {"text": "What is your price?"}))
        )
        assert unexplained["status"] == "unsupported"
        assert unexplained["score_is_calibrated"] is False
        assert "match_score" not in unexplained
        checked = json.loads(
            _text(
                await client.call_tool(
                    "check_claims",
                    {
                        "draft": "Hello Maya,\n\nHow is the rollout going?\n\nBest regards",
                        "pack": "fieldstone-demo",
                    },
                )
            )
        )
        assert checked["status"] == "SHIPPABLE"
        assert checked["blocked"] == []
        bad_pack = json.loads(
            _text(await client.call_tool("check_claims", {"draft": "Hello.", "pack": "missing-pack"}))
        )
        assert "error" in bad_pack
        bad_channel = json.loads(
            _text(
                await client.call_tool(
                    "route_objection",
                    {"text": "How do we know this AI system is not high-risk?", "channel": "sms"},
                )
            )
        )
        assert "error" in bad_channel


def test_streamable_http_refuses_a_public_host():
    with pytest.raises(ValueError, match="loopback"):
        assert_loopback("0.0.0.0")
    assert assert_loopback("127.0.0.1") == "127.0.0.1"
    with pytest.raises(SystemExit) as exc:
        main(["--transport", "streamable-http", "--host", "0.0.0.0"])
    assert exc.value.code == 1


def test_main_stdio_and_loopback_do_not_listen(monkeypatch: pytest.MonkeyPatch):
    calls: list[tuple[str, dict[str, object]]] = []

    class FakeServer:
        def run(self, transport: str, **kwargs):
            calls.append((transport, kwargs))

    monkeypatch.setattr("orchestrator.mcp_server.build_server", lambda: FakeServer())
    main(["--transport", "stdio"])
    main(["--transport", "streamable-http", "--host", "localhost", "--port", "8765"])
    assert calls[0] == ("stdio", {})
    assert calls[1][0] == "streamable-http"
    assert calls[1][1]["host"] == "localhost"
    assert calls[1][1]["port"] == 8765
    with pytest.raises(SystemExit) as exc:
        main(["--transport", "sse"])
    assert exc.value.code == 2
