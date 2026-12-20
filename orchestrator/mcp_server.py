"""Read-only MCP server for cards and the Claim Firewall.

Tools return approved card text verbatim. Nothing in this module sends email
or writes to a CRM. Streamable HTTP binds to loopback only. SSE is not offered.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from orchestrator.firewall import evaluate_draft, load_pack
from orchestrator.firewall.pack import PackError
from orchestrator.objection_copilot.cards import card_payload
from orchestrator.objection_copilot.schemas import Channel, ObjectionInput, ObjectionRequest
from orchestrator.objection_copilot.service import (
    SCORE_NOTE,
    ObjectionCopilot,
    UnsupportedObjectionError,
)

_CARD_RULES = (
    "Return cards verbatim. Never paraphrase legal claims. "
    "If the result says clarify, ask the user."
)
_LOOPBACK = frozenset({"127.0.0.1", "localhost", "::1"})
_CHANNELS = frozenset({"spoken", "written", "both"})


def build_server() -> Any:
    """Build an in-process server. The ``mcp`` package is imported here."""

    from mcp.server import MCPServer
    from mcp.types import ToolAnnotations

    server = MCPServer(
        name="agentic-gtm",
        instructions=(
            "Read-only tools for the EU AI Act objection cards and the Claim Firewall. "
            + _CARD_RULES
        ),
    )
    annotations = ToolAnnotations(
        read_only_hint=True,
        destructive_hint=False,
        open_world_hint=False,
    )
    copilot = ObjectionCopilot()

    @server.tool(
        name="route_objection",
        description=(
            "Match one objection to an approved card and return the copilot JSON. "
            + _CARD_RULES
        ),
        annotations=annotations,
        structured_output=False,
    )
    def route_objection(text: str, channel: str = "both") -> str:
        if channel not in _CHANNELS:
            return _dump({"error": "channel must be spoken, written, or both"})
        request = ObjectionRequest(
            objection=ObjectionInput(text=text, channel=_as_channel(channel))
        )
        try:
            result = copilot.respond(request)
        except UnsupportedObjectionError as exc:
            return _dump({"status": "unsupported", "message": str(exc)})
        return _dump(result.model_dump(mode="json"))

    @server.tool(
        name="get_card",
        description=(
            "Return one approved card by objection id. Spoken, written, and claims "
            "are copied from the card. " + _CARD_RULES
        ),
        annotations=annotations,
        structured_output=False,
    )
    def get_card(objection_id: str) -> str:
        card = copilot.cards_by_id.get(objection_id)
        if card is None:
            return _dump({"error": f"unknown card: {objection_id}"})
        return _dump(card_payload(card))

    @server.tool(
        name="list_categories",
        description=(
            "List approved objection categories. Keywords and titles are copied "
            "from the catalog. " + _CARD_RULES
        ),
        annotations=annotations,
        structured_output=False,
    )
    def list_categories() -> str:
        return _dump({"categories": copilot.catalog()})

    @server.tool(
        name="explain_score",
        description=(
            "Explain the uncalibrated match score for one objection. "
            "Does not invent a score when nothing matched. " + _CARD_RULES
        ),
        annotations=annotations,
        structured_output=False,
    )
    def explain_score(text: str) -> str:
        request = ObjectionRequest(objection=ObjectionInput(text=text, channel="both"))
        try:
            result = copilot.respond(request)
        except UnsupportedObjectionError as exc:
            return _dump(
                {
                    "status": "unsupported",
                    "message": str(exc),
                    "score_is_calibrated": False,
                    "note": SCORE_NOTE,
                }
            )
        classification = result.classification
        return _dump(
            {
                "status": result.status,
                "objection_id": classification.objection_id,
                "match_method": classification.match_method,
                "match_score": classification.match_score,
                "score_basis": classification.score_basis,
                "score_is_calibrated": classification.score_is_calibrated,
                "note": SCORE_NOTE,
            }
        )

    @server.tool(
        name="check_claims",
        description=(
            "Run the Claim Firewall on one draft. Returns the policy decision. "
            "Does not approve a sentence the firewall blocked. " + _CARD_RULES
        ),
        annotations=annotations,
        structured_output=False,
    )
    def check_claims(draft: str, pack: str = "fieldstone-demo") -> str:
        try:
            loaded = load_pack(pack)
        except PackError as exc:
            return _dump({"error": str(exc)})
        return _dump(evaluate_draft(draft, loaded).to_dict())

    return server


def assert_loopback(host: str) -> str:
    """Refuse any HTTP bind that is not loopback."""

    if host not in _LOOPBACK:
        raise ValueError(f"streamable HTTP must bind to loopback, not {host}")
    return host


def main(argv: list[str] | None = None) -> None:
    """Console entry for ``agentic-gtm-mcp``."""

    parser = argparse.ArgumentParser(prog="agentic-gtm-mcp")
    parser.add_argument("--transport", choices=("stdio", "streamable-http"), default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    server = build_server()
    if args.transport == "stdio":
        server.run("stdio")
        return
    try:
        host = assert_loopback(args.host)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1) from exc
    server.run("streamable-http", host=host, port=args.port)


def _as_channel(channel: str) -> Channel:
    if channel == "spoken":
        return "spoken"
    if channel == "written":
        return "written"
    return "both"


def _dump(payload: object) -> str:
    return json.dumps(payload)
