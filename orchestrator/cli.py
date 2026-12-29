"""Local CLI for the objection copilot and the BDR agent.

``ask`` calls :class:`ObjectionCopilot` directly. It does not load provider
keys or read a dotenv file. ``agent``, ``drafts``, and ``check`` run the
Claim Firewall path. ``eval`` lists harnesses. ``mcp`` stays reserved and exits 1.
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import cast

from orchestrator.agent.commands import add_parser, dispatch
from orchestrator.objection_copilot import ObjectionCopilot, UnsupportedObjectionError
from orchestrator.objection_copilot.schemas import Channel, ObjectionInput, ObjectionRequest
from orchestrator.objection_copilot.service import LEGAL_NOTICE
from orchestrator.otel_genai import content_hash, start

EXIT_READY = 0
EXIT_RESERVED = 1
EXIT_CLARIFY = 2
EXIT_UNSUPPORTED = 3

_RESERVED = ("mcp",)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agentic-gtm")
    sub = parser.add_subparsers(dest="command", required=True)

    ask = sub.add_parser("ask", help="Match an objection to an approved card")
    ask.add_argument("objection", help="Buyer objection text")
    ask.add_argument(
        "--channel",
        choices=("spoken", "written", "both"),
        default="both",
        help="Which card text to print (default: both)",
    )
    ask.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Print the copilot result as JSON",
    )

    add_parser(sub)
    export = sub.add_parser("export-cards", help="Print approved objection cards as JSON")
    export.add_argument("--json", action="store_true", dest="as_json")
    sub.add_parser("eval", help="List evals, which are free, and the latest result")
    init = sub.add_parser("init", help="Start a company pack. Approves nothing.")
    init.add_argument("--workspace", required=True)
    init.add_argument("--name", required=True)
    init.add_argument("--product", required=True)
    init.add_argument("--disclaimer", default=None)
    imported = sub.add_parser("import", help="Propose claims from local files. Approves nothing.")
    imported.add_argument("--workspace", required=True)
    imported.add_argument("--name", required=True)
    imported.add_argument("--from", action="append", required=True, dest="sources")
    approve = sub.add_parser("approve", help="Approve one proposed claim.")
    approve.add_argument("--workspace", required=True)
    approve.add_argument("--name", required=True)
    approve.add_argument("--id", required=True)
    approve.add_argument("--owner", required=True)
    approve.add_argument("--expires", required=True)
    approve.add_argument("--source-url", required=True)
    work = sub.add_parser("work", help="Advance one run until a person must decide. Nothing is sent.")
    work.add_argument("--store", required=True)
    work.add_argument("--account", required=True)
    work.add_argument("--pack", default="fieldstone-demo")
    decide = sub.add_parser("decide", help="approve, edit, reject, snooze, or override one run.")
    decide.add_argument("--store", required=True)
    decide.add_argument("--run", required=True)
    decide.add_argument("--action", required=True, choices=("approve", "edit", "reject", "snooze", "override"))
    decide.add_argument("--reason", default="")
    decide.add_argument("--text", default="")
    morning = sub.add_parser("morning", help="Rank at most 10 local signals. Fetches nothing.")
    morning.add_argument("--book", required=True)
    morning.add_argument("--today", required=True)
    morning.add_argument("--pages", default=None)
    morning.add_argument("--product", default="")
    morning.add_argument("--claims", default=None)
    morning.add_argument("--followups", default=None)
    morning.add_argument("--drafts", default=None)
    morning.add_argument("--suppress", default=None)
    morning.add_argument("--store", default=None)
    doctor = sub.add_parser("doctor", help="Local checks. No network.")
    doctor.add_argument("--store", default=None)
    export = sub.add_parser("export-account", help="Print one account as JSON.")
    export.add_argument("--store", required=True)
    export.add_argument("--account", required=True)
    delete = sub.add_parser("delete-account", help="Delete one account. Keeps the audit chain.")
    delete.add_argument("--store", required=True)
    delete.add_argument("--account", required=True)
    suppress = sub.add_parser("suppress", help="Do not start a run for this account.")
    suppress.add_argument("--store", required=True)
    suppress.add_argument("--account", required=True)
    suppress.add_argument("--reason", required=True)
    backup = sub.add_parser("backup", help="Copy the run store.")
    backup.add_argument("--store", required=True)
    backup.add_argument("--to", required=True)
    report = sub.add_parser("report", help="Write the section 4 numbers.")
    report.add_argument("--out", required=True)
    for name in _RESERVED:
        sub.add_parser(name, help="Reserved for a later phase")
    return parser


def main(argv: list[str] | None = None) -> None:
    """Console entry. Raises ``SystemExit`` with the command's status code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command in _RESERVED:
        print(f"{args.command} is not available yet", file=sys.stderr)
        raise SystemExit(EXIT_RESERVED)
    if args.command == "ask":
        raise SystemExit(_ask(args.objection, args.channel, args.as_json))
    if args.command == "export-cards":
        raise SystemExit(_export_cards(args.as_json))
    if args.command == "eval":
        raise SystemExit(_eval_catalog())
    if args.command in {"init", "import", "approve"}:
        raise SystemExit(_company(args))
    if args.command in {"work", "decide"}:
        raise SystemExit(_gtm(args))
    if args.command == "morning":
        raise SystemExit(_morning(args))
    if args.command == "doctor":
        raise SystemExit(_doctor(args))
    if args.command in {"export-account", "delete-account", "suppress", "backup", "report"}:
        raise SystemExit(_records(args))
    raise SystemExit(dispatch(args))


def _gtm(args: argparse.Namespace) -> int:
    from pathlib import Path

    from orchestrator.gtm import GtmError, RunStore

    store = RunStore(Path(args.store))
    try:
        if args.command == "work":
            run_id = store.start(args.account, args.pack)
            state = store.state(run_id)
            for _ in range(6):
                state = store.advance(run_id)
                if state in {"awaiting_human", "blocked", "failed", "approved", "rejected"}:
                    break
            print(f"{run_id} {state}")
            return 0
        action = args.action
        if action == "approve":
            state = store.approve(args.run)
        elif action == "edit":
            state = store.edit(args.run, args.text)
        elif action == "reject":
            state = store.reject(args.run, args.reason)
        elif action == "snooze":
            state = store.snooze(args.run)
        else:
            state = store.override(args.run, args.reason)
        print(state)
        return 0
    except GtmError as exc:
        print(str(exc), file=sys.stderr)
        return 1


def _morning(args: argparse.Namespace) -> int:
    from pathlib import Path

    from orchestrator.gtm.morning import MorningError, run_morning
    from orchestrator.gtm.store import RunStore

    def _read(path: str | None) -> list[dict[str, str]]:
        if not path:
            return []
        loaded = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(loaded, list):
            raise MorningError("expected a JSON list")
        return [dict(item) for item in loaded]

    try:
        drafts = _read(args.drafts)
        claims = _read(args.claims)
        store = None
        if args.store:
            store = RunStore(Path(args.store))
            extra_drafts, extra_claims = store.queue_facts()
            drafts = [*extra_drafts, *drafts]
            claims = [*extra_claims, *claims]
        suppressed = set()
        if store is not None:
            suppressed.update(store.suppressed_ids())
        if args.suppress:
            suppressed.update(
                line.strip()
                for line in Path(args.suppress).read_text(encoding="utf-8").splitlines()
                if line.strip()
            )
        items = run_morning(
            Path(args.book),
            today=str(args.today),
            pages=_read(args.pages),
            product=str(args.product),
            claims=claims,
            followups=_read(args.followups),
            drafts=drafts,
            suppressed=suppressed,
        )
    except (MorningError, json.JSONDecodeError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    for item in items:
        print(json.dumps(item, sort_keys=True))
    return 0


def _doctor(args: argparse.Namespace) -> int:
    from pathlib import Path

    from orchestrator.gtm.report import doctor_lines

    store = Path(args.store) if args.store else None
    lines = doctor_lines(store)
    print("\n".join(lines))
    return 0 if lines[0] == "send: no" and "pack: ok" in lines else 1


def _records(args: argparse.Namespace) -> int:
    from pathlib import Path

    from orchestrator.gtm import GtmError, RunStore
    from orchestrator.gtm.report import section4

    try:
        if args.command == "report":
            payload = section4(Path(__file__).resolve().parents[1])
            Path(args.out).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            print(args.out)
            return 0
        store = RunStore(Path(args.store))
        if args.command == "export-account":
            json.dump(store.export_account(args.account), sys.stdout, indent=2, sort_keys=True)
            sys.stdout.write("\n")
            return 0
        if args.command == "delete-account":
            store.delete_account(args.account)
            print("deleted")
            return 0
        if args.command == "suppress":
            store.suppress(args.account, args.reason)
            print("suppressed")
            return 0
        store.backup(Path(args.to))
        print(args.to)
        return 0
    except GtmError as exc:
        print(str(exc), file=sys.stderr)
        return 1


def _company(args: argparse.Namespace) -> int:
    from pathlib import Path

    from orchestrator.company import CompanyError, approve_one, import_docs, init_company

    workspace = Path(args.workspace)
    name = str(args.name)
    try:
        if args.command == "init":
            folder = init_company(workspace, name, str(args.product), args.disclaimer)
            print(folder)
            print("approved: 0")
            return 0
        if args.command == "import":
            added = import_docs(workspace, name, [Path(item) for item in args.sources])
            if not added:
                print("proposed: 0")
                return 0
            for item in added:
                print(f"{item['id']}\t{item['text']}")
            print(f"proposed: {len(added)}")
            return 0
        claim = approve_one(
            workspace,
            name,
            str(args.id),
            owner=str(args.owner),
            expires=str(args.expires),
            source_url=str(args.source_url),
        )
        print(f"approved: {claim['id']}")
        return 0
    except CompanyError as exc:
        print(str(exc), file=sys.stderr)
        return 1


def _ask(objection: str, channel: str, as_json: bool) -> int:
    copilot = ObjectionCopilot()
    selected = cast(Channel, channel)
    request = ObjectionRequest(objection=ObjectionInput(text=objection, channel=selected))
    with start(
        "chat",
        {
            "gen_ai.operation.name": "chat",
            "gen_ai.provider.name": "offline",
            "gen_ai.request.model": "none",
            "agentic_gtm.input.sha256": content_hash(objection),
        },
    ):
        return _ask_loaded(copilot, request, channel, as_json)


def _ask_loaded(
    copilot: ObjectionCopilot,
    request: ObjectionRequest,
    channel: str,
    as_json: bool,
) -> int:
    try:
        result = copilot.respond(request)
    except UnsupportedObjectionError as exc:
        categories = sorted(card["objection_id"] for card in copilot.catalog())
        if as_json:
            json.dump(
                {"status": "unsupported", "message": str(exc), "categories": categories},
                sys.stdout,
                indent=2,
            )
            sys.stdout.write("\n")
        else:
            print(str(exc))
            print("Known categories: " + ", ".join(categories))
        return EXIT_UNSUPPORTED

    if result.clarification is not None:
        if as_json:
            sys.stdout.write(result.model_dump_json(indent=2))
            sys.stdout.write("\n")
        else:
            clarification = result.clarification
            print(f"reason: {clarification.reason}")
            print(clarification.question)
            print("candidates:")
            for candidate in clarification.candidates:
                print(
                    f"{candidate.objection_id} | {candidate.category} | {candidate.title}"
                )
            print(LEGAL_NOTICE)
        return EXIT_CLARIFY

    if as_json:
        sys.stdout.write(result.model_dump_json(indent=2))
        sys.stdout.write("\n")
        return EXIT_READY

    classification = result.classification
    response = result.response
    print(f"objection_id: {classification.objection_id}")
    print(f"category: {classification.category}")
    print(f"status: {result.status}")
    print(f"channel: {response.channel}")
    if channel in ("spoken", "both"):
        print("spoken:")
        print(response.spoken)
    if channel in ("written", "both"):
        print("written:")
        print(response.written)
    print("sources:")
    for source in result.sources:
        print(f"{source.reference_id} | {source.verification} | {source.url}")
        if source.verification_note:
            print(f"  {source.verification_note}")
    print(result.legal_notice)
    return EXIT_READY


def export_cards_payload() -> dict[str, object]:
    """Card text for the static explorer. No keyword lists, so the page cannot route."""

    from orchestrator.objection_copilot.cards import APPROVED_CARDS, card_payload

    cards: list[dict[str, object]] = []
    for card in APPROVED_CARDS:
        item = card_payload(card)
        for key in ("keywords", "persona_keywords", "context_keywords", "roles"):
            item.pop(key, None)
        item["counsel_label"] = (
            "pending counsel" if item.get("counsel_status") == "pending" else item.get("counsel_status")
        )
        cards.append(item)
    return {"legal_notice": LEGAL_NOTICE, "cards": cards}


def _eval_catalog() -> int:
    from orchestrator.measured import render_eval_catalog

    sys.stdout.write(render_eval_catalog() + "\n")
    return EXIT_READY


def _export_cards(as_json: bool) -> int:
    del as_json
    payload = export_cards_payload()
    json.dump(payload, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return EXIT_READY


if __name__ == "__main__":
    main()
