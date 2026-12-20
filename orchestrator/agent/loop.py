"""Researcher, writer, firewall. Two rewrites, then block. No sending."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from orchestrator.agent.corpus import Account, AccountError, load_account
from orchestrator.agent.errors import BudgetError, DraftError
from orchestrator.agent.queue import DraftQueue
from orchestrator.agent.runtime import AgentRuntime
from orchestrator.agent.trace import new_trace, write_trace
from orchestrator.firewall import evaluate_draft, load_pack
from orchestrator.firewall.extract import extract_draft
from orchestrator.firewall.pack import PackError
from orchestrator.firewall.types import (
    ApprovedPack,
    DraftStatus,
    PolicyDecision,
    Receipt,
    SentenceKind,
    SourceType,
    Verdict,
)
from orchestrator.otel_genai import content_hash, stamp_usage, start

MAX_REWRITES = 2


@dataclass(frozen=True)
class DraftVersion:
    version: int
    text: str
    status: str
    rows: tuple[dict[str, str], ...]


@dataclass(frozen=True)
class DraftRun:
    status: str
    run_id: str
    draft: str
    decision: PolicyDecision
    trace_path: Path | None
    queue_id: str | None
    writer_notice: str
    rewrites: int
    versions: tuple[DraftVersion, ...] = ()
    injection_events: tuple[dict[str, Any], ...] = ()


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def new_run_id() -> str:
    return "run-" + uuid.uuid4().hex[:16]


def verdict_rows(draft: str, pack: ApprovedPack, decision: PolicyDecision) -> list[dict[str, str]]:
    """One row per sentence, plus any blocked receipt that is not itself a sentence."""

    receipts = {receipt.claim_text: receipt for receipt in decision.receipts}
    rows: list[dict[str, str]] = []
    for sentence in extract_draft(draft, pack.lexicon()):
        if sentence.kind is SentenceKind.NON_CLAIM:
            rows.append(
                {
                    "sentence": sentence.text,
                    "verdict": "NON_CLAIM",
                    "reason": sentence.non_claim_reason or "",
                }
            )
            continue
        receipt = receipts.get(sentence.text)
        if receipt is None:
            rows.append(
                {
                    "sentence": sentence.text,
                    "verdict": Verdict.UNSUPPORTED.value,
                    "reason": "missing receipt",
                }
            )
            continue
        rows.append(
            {
                "sentence": sentence.text,
                "verdict": receipt.verdict.value,
                "reason": receipt.reason,
            }
        )
    seen = {row["sentence"] for row in rows}
    for receipt in decision.blocked:
        if receipt.claim_text in seen:
            continue
        rows.append(
            {
                "sentence": receipt.claim_text,
                "verdict": receipt.verdict.value,
                "reason": receipt.reason,
            }
        )
    return rows


def run_draft(
    account_id: str,
    pack_name: str,
    runtime: AgentRuntime,
    *,
    runs_root: Path,
    queue: DraftQueue | None,
    run_id: str | None = None,
    created_at: str | None = None,
    pack_root: Path | None = None,
) -> DraftRun:
    """Run one account. A blocked draft is not queued."""

    try:
        load_account(account_id)
        pack = load_pack(pack_name, root=pack_root)
    except (AccountError, PackError) as exc:
        raise DraftError(str(exc)) from exc
    run_id = run_id or new_run_id()
    created_at = created_at or utc_now()
    account = load_account(account_id)
    with start("invoke_agent", _invoke_attributes(runtime, account)) as span:
        try:
            return _execute(
                account_id,
                pack_name,
                pack,
                runtime,
                runs_root=runs_root,
                queue=queue,
                run_id=run_id,
                created_at=created_at,
            )
        finally:
            _ids, usage, _cost = runtime.usage()
            stamp_usage(span, usage)


def _execute(
    account_id: str,
    pack_name: str,
    pack: ApprovedPack,
    runtime: AgentRuntime,
    *,
    runs_root: Path,
    queue: DraftQueue | None,
    run_id: str,
    created_at: str,
) -> DraftRun:
    try:
        bundle = runtime.research(load_account(account_id))
    except BudgetError as exc:
        return _close(
            runtime,
            account_id=account_id,
            pack_name=pack_name,
            run_id=run_id,
            created_at=created_at,
            runs_root=runs_root,
            queue=None,
            draft="",
            decision=_manual_block(str(exc), "(no draft)"),
            steps=[{"step_id": "research", "name": "researcher", "status": "budget"}],
            tool_calls=[],
            facts=[],
            drafts=[],
            events=[],
            rewrites=0,
        )
    steps: list[dict[str, Any]] = [{"step_id": "research", "name": "researcher", "status": "ok"}]
    drafts: list[dict[str, Any]] = []
    versions: list[DraftVersion] = []
    draft = ""
    decision = _manual_block("writer produced no draft", "(no draft)")
    rewrites = 0
    previous: str | None = None
    blocked: tuple[Receipt, ...] = ()
    while True:
        step_no = rewrites + 1
        try:
            draft = runtime.write(
                load_account(account_id),
                pack,
                bundle.facts,
                previous=previous,
                blocked=blocked,
            )
        except BudgetError as exc:
            decision = _manual_block(str(exc), draft or "(no draft)")
            steps.append(
                {"step_id": f"writer-{step_no}", "name": runtime.notice, "status": "budget"}
            )
            break
        steps.append({"step_id": f"writer-{step_no}", "name": runtime.notice, "status": "ok"})
        decision = evaluate_draft(draft, pack, bundle.facts)
        try:
            decision = runtime.maybe_verify(draft, decision)
        except BudgetError as exc:
            decision = _manual_block(str(exc), draft)
            steps.append(
                {"step_id": f"verify-{step_no}", "name": "claim-firewall", "status": "budget"}
            )
            version, document = _snapshot(step_no, draft, pack, decision)
            versions.append(version)
            drafts.append(document)
            break
        version, document = _snapshot(step_no, draft, pack, decision)
        versions.append(version)
        drafts.append(document)
        steps.append(
            {
                "step_id": f"verify-{step_no}",
                "name": "claim-firewall",
                "status": decision.status.value,
            }
        )
        if decision.status is DraftStatus.SHIPPABLE or decision.fail_closed:
            break
        if rewrites >= MAX_REWRITES:
            break
        previous = draft
        blocked = decision.blocked
        rewrites += 1
    ship = decision.status is DraftStatus.SHIPPABLE and not decision.fail_closed
    return _close(
        runtime,
        account_id=account_id,
        pack_name=pack_name,
        run_id=run_id,
        created_at=created_at,
        runs_root=runs_root,
        queue=queue if ship else None,
        draft=draft,
        decision=decision,
        steps=steps,
        tool_calls=list(bundle.tool_calls),
        facts=[_fact_dict(fact) for fact in bundle.facts],
        drafts=drafts,
        events=list(bundle.events),
        rewrites=rewrites,
        versions=tuple(versions),
    )


def _close(
    runtime: AgentRuntime,
    *,
    account_id: str,
    pack_name: str,
    run_id: str,
    created_at: str,
    runs_root: Path,
    queue: DraftQueue | None,
    draft: str,
    decision: PolicyDecision,
    steps: list[dict[str, Any]],
    tool_calls: list[dict[str, Any]],
    facts: list[dict[str, Any]],
    drafts: list[dict[str, Any]],
    events: list[dict[str, Any]],
    rewrites: int,
    versions: tuple[DraftVersion, ...] = (),
) -> DraftRun:
    ship = decision.status is DraftStatus.SHIPPABLE and not decision.fail_closed
    if ship and queue is not None:
        approval = "pending"
    elif ship:
        approval = "not_queued"
    else:
        approval = "blocked"
    model_ids, token_usage, cost = runtime.usage()
    document = new_trace(
        run_id,
        created_at=created_at,
        approval_state=approval,
        steps=steps,
        tool_calls=tool_calls,
        facts=facts,
        drafts=drafts,
        claims=[receipt.to_dict() for receipt in decision.receipts],
        injection_events=events,
        model_ids=model_ids,
        token_usage=token_usage,
        cost=cost,
    )
    trace_path = write_trace(document, runs_root)
    queue_id = None
    if approval == "pending" and queue is not None:
        queue_id = queue.enqueue(
            account_id=account_id,
            pack=pack_name,
            body=draft,
            writer_notice=runtime.notice,
            trace_path=str(trace_path),
            created_at=created_at,
        )
    status = "pending" if queue_id else approval
    return DraftRun(
        status=status,
        run_id=run_id,
        draft=draft,
        decision=decision,
        trace_path=trace_path,
        queue_id=queue_id,
        writer_notice=runtime.notice,
        rewrites=rewrites,
        versions=versions,
        injection_events=tuple(events),
    )


def _snapshot(
    step_no: int,
    draft: str,
    pack: ApprovedPack,
    decision: PolicyDecision,
) -> tuple[DraftVersion, dict[str, Any]]:
    version = DraftVersion(
        version=step_no,
        text=draft,
        status=decision.status.value,
        rows=tuple(verdict_rows(draft, pack, decision)),
    )
    document = {
        "version": step_no,
        "text": draft,
        "status": decision.status.value,
        "receipts": [receipt.to_dict() for receipt in decision.receipts],
    }
    return version, document


def _invoke_attributes(runtime: AgentRuntime, account: Account) -> dict[str, str]:
    blob = "\n".join(
        [account.company, account.buyer_name, *[page.text for page in account.pages]]
    )
    return {
        "gen_ai.operation.name": "invoke_agent",
        "gen_ai.provider.name": str(getattr(runtime, "provider_name", "unknown")),
        "gen_ai.request.model": str(getattr(runtime, "request_model", "none")),
        "agentic_gtm.prospect.sha256": content_hash(blob),
    }


def _manual_block(reason: str, claim_text: str) -> PolicyDecision:
    receipt = Receipt(
        claim_text=claim_text,
        verdict=Verdict.UNSUPPORTED,
        reason=reason,
        source_type=SourceType.NONE,
        source_id=None,
        url=None,
        quote=None,
        quote_char_span=None,
        source_sha256=None,
    )
    return PolicyDecision(
        status=DraftStatus.BLOCKED,
        receipts=(receipt,),
        blocked=(receipt,),
    )


def _fact_dict(fact: Any) -> dict[str, Any]:
    return {
        "fact_id": fact.fact_id,
        "entity": fact.entity,
        "attribute": fact.attribute,
        "quote": fact.quote,
        "quote_char_span": list(fact.quote_char_span),
        "source_url": fact.source_url,
        "source_sha256": fact.source_sha256,
        "injection_flagged": fact.injection_flagged,
    }
