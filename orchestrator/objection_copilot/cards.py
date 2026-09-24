"""Approved objection cards used by the live Copilot path."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from orchestrator.evals.taxonomy import OBJECTION_TAXONOMY

EU_SOURCE = "https://eur-lex.europa.eu/eli/reg/2024/1689/oj"
AS_OF = "2026-09-22"
KNOWLEDGE_VERSION = "kb-2026-09-22.provisional"


@dataclass(frozen=True)
class ApprovedCard:
    objection_id: str
    category: str
    title: str
    spoken: str
    written: str
    discovery_question: str
    next_step: str
    keywords: tuple[str, ...]
    source: str
    source_title: str
    counsel_status: Literal["pending", "approved"] = "pending"


_BASE_QUESTIONS = {
    "1.1": "Which obligation or date is driving the request to wait?",
    "1.2": "Which legal or DPO question would make a review useful now?",
    "2.1": "What is the intended purpose, affected population, and deployment context?",
    "2.2": "Which planned changes could alter the intended purpose or role?",
    "3.1": "Which alleged violation or risk is the concern about?",
    "4.1": "Which security evidence does your team need to review?",
    "4.2": "Who can pause, review, and override the system in your process?",
    "5.1": "Which documented requirements should we compare side by side?",
    "6.1": "Which processing activity creates the overlapping GDPR and AI Act concern?",
    "7.1": "Who owns AI-literacy training for the people operating the system?",
    "7.2": "Which deployer checklist item is currently unclear?",
    "7.3": (
        "Is the system used by a public body or public-service provider, "
        "or in a sensitive sector?"
    ),
    "8.1": "What configuration or modification could change the provider/deployer role?",
    "9.1": "Where will customers interact with the AI or encounter synthetic content?",
    "10.1": "Which upstream model documentation and contractual assurances are available?",
}

_BASE_SPOKEN = {
    "1.1": (
        "The Act's obligations are phased, so I would not make a blanket promise. "
        "Let us map the specific use case and the date that matters to your deployment."
    ),
    "1.2": (
        "That is a sensible review point, not a reason to stop indefinitely. "
        "I can prepare the use-case questions for legal or the DPO; counsel retains "
        "the final determination."
    ),
    "2.1": (
        "The product label alone does not settle the classification. The intended "
        "purpose and deployment context matter, so I would not promise a conclusion "
        "before mapping them with counsel."
    ),
    "2.2": (
        "Reclassification is a possibility to plan for, not a reason to make an "
        "unsupported promise. I can help identify the changes and evidence your team "
        "should monitor."
    ),
    "3.1": (
        "The penalty discussion needs the specific violation and role. I would avoid "
        "a blanket number and map the concern to the applicable provision with counsel."
    ),
    "4.1": (
        "Article 15 evidence should be use-case specific. I can outline the robustness, "
        "access, logging, and incident topics your security reviewer may need."
    ),
    "4.2": (
        "Human oversight is about effective review and override, not approving every "
        "action. I can map the operator, review point, and override authority for your "
        "use case."
    ),
    "5.1": (
        "A compliance label is not a complete comparison. I suggest comparing documented "
        "evidence, oversight, documentation, and deployment requirements without assuming "
        "facts about a competitor."
    ),
    "6.1": (
        "The regimes overlap, but they are not interchangeable. I can help separate the "
        "processing questions so your privacy and compliance teams can review them together."
    ),
    "7.1": (
        "AI literacy is context-specific, and the deployer retains responsibility for its "
        "people and use case. I can outline role-based training topics for your team."
    ),
    "7.2": (
        "The deployer keeps the operating duties even when a vendor supplies evidence. "
        "I can map the documented responsibilities and open questions for your implementation plan."
    ),
    "7.3": (
        "A FRIA is conditional, not automatic for every AI use. I can identify the conditions "
        "to check, but the deployer and counsel own the assessment and sign-off."
    ),
    "8.1": (
        "Some configuration or modification choices can change roles. I can help document the "
        "boundaries and change records, then have counsel test the final interpretation."
    ),
    "9.1": (
        "Transparency requirements depend on the interaction and content context. I can show "
        "the disclosure and human-path options, without assuming a universal solution."
    ),
    "10.1": (
        "Using an upstream GPAI model does not automatically transfer every model-provider duty. "
        "I can map the model chain and the evidence your legal reviewer should request."
    ),
}

_KEYWORDS = {
    "1.1": ("wait", "enforceable", "future", "adoption", "date"),
    "1.2": ("legal", "counsel", "hold off", "guidance", "dpo"),
    "2.1": ("high-risk", "high risk", "classification", "classified"),
    "2.2": ("reclass", "change classification", "new purpose", "future high"),
    "3.1": ("penalty", "fine", "35 million", "7%", "risk"),
    "4.1": ("article 15", "cybersecurity", "security", "robustness"),
    "4.2": ("article 14", "human oversight", "override", "human in the loop"),
    "5.1": ("competitor", "other vendor", "also says", "compliant product"),
    "6.1": ("gdpr", "privacy", "personal data", "too much"),
    "7.1": ("article 4", "ai literacy", "training", "people not ready"),
    "7.2": ("deployer", "what must we do", "go live", "responsibility"),
    "7.3": ("fria", "fundamental rights", "rights impact"),
    "8.1": ("reconfig", "modify", "our name", "become the provider"),
    "9.1": ("chatbot", "disclosure", "bot", "synthetic", "marking"),
    "10.1": ("gpai", "foundation model", "model provider", "model chain"),
}


def _build_cards() -> tuple[ApprovedCard, ...]:
    cards: list[ApprovedCard] = []
    for item in OBJECTION_TAXONOMY:
        objection_id = str(item["objection_id"])
        claims = [str(claim) for claim in item.get("core_claims", [])]
        written = " ".join(claims)
        if written and not written.endswith("."):
            written += "."
        cards.append(
            ApprovedCard(
                objection_id=objection_id,
                category=str(item["category"]),
                title=str(item["playbook_objection"]),
                spoken=_BASE_SPOKEN[objection_id],
                written=written,
                discovery_question=_BASE_QUESTIONS[objection_id],
                next_step=str(item["next_step"]),
                keywords=_KEYWORDS[objection_id],
                source=EU_SOURCE,
                source_title="Regulation (EU) 2024/1689, as amended by Regulation (EU) 2026/1744",
            )
        )
    return tuple(cards)


APPROVED_CARDS = _build_cards()
CARDS_BY_ID = {card.objection_id: card for card in APPROVED_CARDS}


def card_payload(card: ApprovedCard) -> dict[str, Any]:
    return {
        "objection_id": card.objection_id,
        "category": card.category,
        "title": card.title,
        "spoken": card.spoken,
        "written": card.written,
        "discovery_question": card.discovery_question,
        "next_step": card.next_step,
        "keywords": list(card.keywords),
        "source": card.source,
        "source_title": card.source_title,
        "as_of": AS_OF,
        "counsel_status": card.counsel_status,
    }
