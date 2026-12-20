"""Pluggable agent runtimes. The offline runtime makes no model call."""

from __future__ import annotations

from typing import Protocol

from orchestrator.agent.corpus import Account
from orchestrator.agent.research import ResearchBundle, research_local
from orchestrator.agent.writers import (
    SCRIPTED_WRITER_LABEL,
    TEMPLATE_WRITER_LABEL,
    drop_blocked,
    lexicon_for,
    scripted_naive_draft,
    template_draft,
)
from orchestrator.firewall.types import ApprovedPack, PolicyDecision, Receipt, ResearchFact
from orchestrator.otel_genai import content_hash, start


class AgentRuntime(Protocol):
    notice: str

    def research(self, account: Account) -> ResearchBundle:
        """Read-only. Returns facts the firewall may use as evidence."""

    def write(
        self,
        account: Account,
        pack: ApprovedPack,
        facts: tuple[ResearchFact, ...],
        *,
        previous: str | None,
        blocked: tuple[Receipt, ...],
    ) -> str:
        """Draft, or rewrite using the blocked receipts."""

    def maybe_verify(self, draft: str, decision: PolicyDecision) -> PolicyDecision:
        """Stricter check only. The default returns the firewall decision."""

    def usage(self) -> tuple[dict[str, str], dict[str, int | None], float | str]:
        """Model ids, token usage, and cost after the calls made so far."""


class OfflineRuntime:
    """Rule researcher plus a template or scripted-naive writer. No keys."""

    provider_name = "offline"
    request_model = "none"

    def __init__(self, writer: str = "template") -> None:
        if writer not in {"template", "scripted-naive"}:
            raise ValueError(f"unknown writer: {writer}")
        self.writer = writer
        self.notice = SCRIPTED_WRITER_LABEL if writer == "scripted-naive" else TEMPLATE_WRITER_LABEL

    def research(self, account: Account) -> ResearchBundle:
        return research_local(account)

    def write(
        self,
        account: Account,
        pack: ApprovedPack,
        facts: tuple[ResearchFact, ...],
        *,
        previous: str | None,
        blocked: tuple[Receipt, ...],
    ) -> str:
        with start("chat", _chat_attributes(account)):
            if blocked and previous is not None:
                return drop_blocked(previous, blocked, lexicon_for(pack, facts))
            if self.writer == "scripted-naive":
                return scripted_naive_draft(account, pack)
            return template_draft(account, pack, facts)

    def maybe_verify(self, draft: str, decision: PolicyDecision) -> PolicyDecision:
        return decision

    def usage(self) -> tuple[dict[str, str], dict[str, int | None], float | str]:
        return (
            {},
            {"input_tokens": 0, "output_tokens": 0, "cache_read_tokens": 0},
            0,
        )


def _chat_attributes(account: Account) -> dict[str, str | int]:
    blob = "\n".join(page.text for page in account.pages)
    return {
        "gen_ai.operation.name": "chat",
        "gen_ai.provider.name": "offline",
        "gen_ai.request.model": "none",
        "gen_ai.usage.input_tokens": 0,
        "gen_ai.usage.output_tokens": 0,
        "agentic_gtm.input.sha256": content_hash(blob),
    }
