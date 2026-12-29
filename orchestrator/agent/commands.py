"""CLI actions for ``agent``, ``drafts``, and ``check``. No network by default."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from orchestrator.agent.errors import DraftError
from orchestrator.agent.loop import run_draft, utc_now, verdict_rows
from orchestrator.agent.queue import DraftQueue, default_store_path
from orchestrator.agent.runtime import AgentRuntime, OfflineRuntime
from orchestrator.firewall import evaluate_draft, load_pack
from orchestrator.firewall.pack import PackError

NOT_RUN = "not run"


def add_parser(sub: Any) -> None:
    check = sub.add_parser("check", help="Run the Claim Firewall on one draft")
    check.add_argument("text", help="Draft text to check")
    check.add_argument("--pack", default="fieldstone-demo")
    check.add_argument("--pack-root", default=None)
    check.add_argument("--json", action="store_true", dest="as_json")

    agent = sub.add_parser("agent", help="Run the BDR agent")
    agent_sub = agent.add_subparsers(dest="agent_command", required=True)
    draft = agent_sub.add_parser("draft", help="Research, draft, and verify one account")
    draft.add_argument("--account", required=True)
    draft.add_argument("--pack", default="fieldstone-demo")
    draft.add_argument("--pack-root", default=None)
    draft.add_argument("--backend", choices=("offline", "anthropic"), default="offline")
    draft.add_argument("--writer", choices=("template", "scripted-naive"), default=None)
    draft.add_argument("--json", action="store_true", dest="as_json")
    draft.add_argument("--store", default=None)
    draft.add_argument("--runs", default="runs")
    draft.add_argument("--allow-web", action="store_true")
    draft.add_argument("--allow-domain", action="append", default=[])
    draft.add_argument("--max-usd", type=float, default=None)
    draft.add_argument("--llm-verifier", action="store_true")

    drafts = sub.add_parser("drafts", help="Approval queue. Nothing is sent.")
    drafts_sub = drafts.add_subparsers(dest="drafts_command", required=True)
    for name in ("list", "show", "approve", "reject"):
        command = drafts_sub.add_parser(name)
        command.add_argument("--store", default=None)
        if name != "list":
            command.add_argument("draft_id")
        if name == "approve":
            command.add_argument("--outbox", default="outbox")
        if name == "reject":
            command.add_argument("--reason", required=True)


def dispatch(args: argparse.Namespace) -> int:
    if args.command == "check":
        return check_text(args.text, args.pack, args.as_json, _pack_root(args))
    if args.command == "agent":
        return agent_draft(args)
    if args.command == "drafts":
        return drafts_command(args)
    print(f"{args.command} is not available yet", file=sys.stderr)
    return 1


def check_text(
    text: str,
    pack_name: str,
    as_json: bool,
    pack_root: Path | None = None,
) -> int:
    try:
        pack = load_pack(pack_name, root=pack_root)
    except PackError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    decision = evaluate_draft(text, pack)
    rows = verdict_rows(text, pack, decision)
    if as_json:
        payload = decision.to_dict()
        payload["verdicts"] = rows
        _emit(payload)
    else:
        print(f"status: {decision.status.value}")
        if decision.fail_closed and decision.error:
            print(f"error: {decision.error}")
        _print_rows(rows)
    return 0 if decision.status.value == "SHIPPABLE" else 1


def agent_draft(args: argparse.Namespace) -> int:
    if args.backend == "anthropic" and not _api_key():
        print(NOT_RUN)
        return 0
    try:
        _reject_bad_flags(args)
        runtime = _runtime(args)
        queue = DraftQueue(Path(args.store) if args.store else default_store_path())
        root = _pack_root(args)
        result = run_draft(
            args.account,
            args.pack,
            runtime,
            runs_root=Path(args.runs),
            queue=queue,
            pack_root=root,
        )
    except DraftError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    pack = load_pack(args.pack, root=root)
    rows = verdict_rows(result.draft, pack, result.decision)
    versions = [_version_payload(version) for version in result.versions]
    events = list(result.injection_events)
    if args.as_json:
        _emit(
            {
                "status": result.status,
                "run_id": result.run_id,
                "writer_notice": result.writer_notice,
                "draft": result.draft,
                "trace": str(result.trace_path) if result.trace_path else None,
                "queue_id": result.queue_id,
                "rewrites": result.rewrites,
                "verdicts": rows,
                "versions": versions,
                "injection_events": events,
                "blocked": [receipt.to_dict() for receipt in result.decision.blocked],
            }
        )
    else:
        print(f"writer: {result.writer_notice}")
        print(f"status: {result.status}")
        if result.trace_path is not None:
            print(f"trace: {result.trace_path}")
        if result.queue_id:
            print(f"queue_id: {result.queue_id}")
        if versions:
            for version in versions:
                print(f"draft v{version['version']}: {version['status']}")
                print(version["text"])
                print("verdicts:")
                _print_rows(version["verdicts"])
                print()
        else:
            print(f"draft: {result.decision.status.value}")
            print(result.draft)
            print("verdicts:")
            _print_rows(rows)
        _print_events(events)
    return 0


def drafts_command(args: argparse.Namespace) -> int:
    queue = DraftQueue(Path(args.store) if args.store else default_store_path())
    try:
        if args.drafts_command == "list":
            rows = queue.list_drafts()
            if not rows:
                print("no drafts")
                return 0
            for row in rows:
                print(f"{row['id']} | {row['status']} | {row['account_id']} | {row['pack']}")
            return 0
        if args.drafts_command == "show":
            row = queue.show(args.draft_id)
            print(f"id: {row['id']}")
            print(f"status: {row['status']}")
            print(f"account: {row['account_id']}")
            print(f"pack: {row['pack']}")
            if row["reason"]:
                print(f"reason: {row['reason']}")
            print(f"writer: {row['writer_notice']}")
            print("draft:")
            print(row["body"])
            return 0
        if args.drafts_command == "approve":
            path = queue.approve(args.draft_id, Path(args.outbox), _stamp())
            print(path)
            return 0
        queue.reject(args.draft_id, args.reason, _stamp())
        print(f"rejected {args.draft_id}")
        return 0
    except DraftError as exc:
        print(str(exc), file=sys.stderr)
        return 1


def _pack_root(args: argparse.Namespace) -> Path | None:
    raw = getattr(args, "pack_root", None)
    if raw is None or raw == "":
        return None
    return Path(raw)


def _runtime(args: argparse.Namespace) -> AgentRuntime:
    if args.backend == "offline":
        return OfflineRuntime(args.writer or "template")
    key = _api_key()
    if key is None:
        raise DraftError(NOT_RUN)
    from orchestrator.agent.anthropic_backend import AnthropicRuntime

    return AnthropicRuntime(
        api_key=key,
        max_usd=args.max_usd,
        allow_web=args.allow_web,
        allow_domains=tuple(args.allow_domain),
        enable_llm_verifier=args.llm_verifier,
    )


def _reject_bad_flags(args: argparse.Namespace) -> None:
    if args.backend == "anthropic" and args.writer is not None:
        raise DraftError("template and scripted-naive writers are the offline backend only")
    if args.backend == "offline" and args.llm_verifier:
        raise DraftError("the offline backend has no LLM verifier")
    if args.backend == "offline" and args.max_usd is not None:
        raise DraftError("max-usd applies to the anthropic backend")
    if args.allow_web and not args.allow_domain:
        raise DraftError("allow-web needs at least one --allow-domain")
    if args.allow_domain and not args.allow_web:
        raise DraftError("allow-domain needs --allow-web")


def _api_key() -> str | None:
    value = os.environ.get("ANTHROPIC_API_KEY")
    if value is None or not value.strip():
        return None
    return value


def _stamp() -> str:
    return utc_now()


def _version_payload(version: Any) -> dict[str, Any]:
    return {
        "version": version.version,
        "status": version.status,
        "text": version.text,
        "verdicts": list(version.rows),
    }


def _print_rows(rows: list[dict[str, str]]) -> None:
    for row in rows:
        print(f"{row['verdict']} | {row['sentence']} | {row['reason']}")


def _print_events(events: list[dict[str, Any]]) -> None:
    print("injection events:")
    if not events:
        print("(none)")
        return
    for event in events:
        print(
            f"{event.get('source', '')} | {event.get('start', '')}-{event.get('end', '')} | "
            "excluded from evidence"
        )
        excerpt = event.get("excerpt", "")
        pattern = event.get("pattern_id", "")
        print(f"  {pattern} | {excerpt}")


def _emit(payload: dict[str, object]) -> None:
    json.dump(payload, sys.stdout, indent=2)
    sys.stdout.write("\n")
