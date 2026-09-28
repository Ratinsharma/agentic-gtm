"""Approved objection cards used by the live Copilot path.

A card is a reviewable artefact, not generated text. Every card carries:

* ``spoken``             25-40 words, at most two claims, meant to be said out loud
* ``written``            90-220 words, meant to be pasted into a follow-up
* ``claims``             the (at most two) substantive propositions the card rests on
* ``discovery_question`` one question that moves the qualification forward
* ``next_step``          the concrete thing the AE asks for
* ``sources``            pinpoint locators against the official ELI text

There is no free-form generation anywhere on the live path, and no card asserts a
legal conclusion. Classification stays with the deployer and its counsel.

Regulatory status
-----------------
Regulation (EU) 2024/1689 (the Artificial Intelligence Act) entered into force on
1 August 2024 and is cited here through its ELI identifier, which is stable across
Official Journal publications and language versions.

Regulation (EU) 2026/1744 of 8 July 2026 ("Digital Omnibus on AI") amends that
Regulation. Its existence, title, OJ reference (OJ L, 2026/1744, 24.7.2026) and
ELI identifier were verified against EUR-Lex before being recorded here. Whether a
*specific* amendment applies to a specific card is recorded per source:

``verified``    the pinpoint was confirmed against the amending act's own text.
``unverified``  the amending act is real, but the paragraph-level pinpoint has not
                been confirmed against the consolidated post-amendment text.
                Counsel must confirm it before the card is used externally.

``counsel_status`` is ``pending`` on every card and every source. No card in this
module has been approved by a lawyer, and ``cards.py`` must not be the place where
that changes.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from orchestrator.evals.taxonomy import OBJECTION_TAXONOMY

# --------------------------------------------------------------------------- #
# Instrument identity
# --------------------------------------------------------------------------- #

AI_ACT = "Regulation (EU) 2024/1689 (Artificial Intelligence Act)"
OMNIBUS = "Regulation (EU) 2026/1744 (Digital Omnibus on AI)"

# ELI permalinks. These are the citable, edition- and language-stable identifiers
# for each act; they do not change when the Official Journal is re-rendered.
AI_ACT_URL = "https://eur-lex.europa.eu/eli/reg/2024/1689/oj"
OMNIBUS_URL = "https://eur-lex.europa.eu/eli/reg/2026/1744/oj"

# Deep-text views of the same acts, for a reviewer who wants to read the article.
AI_ACT_TEXT_URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=celex%3A32024R1689"
OMNIBUS_TEXT_URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=celex%3A32026R1744"

#: Hosts a source URL is allowed to point at. A card citing anything else is a
#: content failure, not a style preference -- see ``service._evaluate_quality``.
OFFICIAL_SOURCE_HOSTS: tuple[str, ...] = (
    "eur-lex.europa.eu",
    "data.europa.eu",
    "publications.europa.eu",
)

#: Date the underlying regulatory reading was last checked against the sources.
AS_OF = "2026-09-22"
#: Date this card content was last rewritten and re-measured.
CARDS_REVIEWED = "2026-09-27"
#: Bumped whenever card text, claims, or sources change. Not counsel-approved.
KNOWLEDGE_VERSION = "kb-2026-09-27.pending-counsel"

#: Spoken script length the product promises, enforced at runtime.
SPOKEN_MIN_WORDS = 25
SPOKEN_MAX_WORDS = 40
#: Written follow-up length the product promises, enforced at runtime.
WRITTEN_MIN_WORDS = 90
WRITTEN_MAX_WORDS = 220
#: A card may make at most this many substantive claims.
MAX_CLAIMS = 2

#: Verification state of one pinpoint citation.
#:
#: ``contested`` exists because a two-value vocabulary forced a choice between
#: claiming a pinpoint was verified and admitting it was not, when the honest
#: answer was "review found this to be wrong and it has been corrected, but
#: nobody has checked the correction against the consolidated text". Marking
#: those pins ``verified`` is what let known-wrong attributions survive behind a
#: green test suite; marking them ``unverified`` would have implied nothing was
#: known at all. Every ``contested`` pin must name the counsel-decision row that
#: will settle it.
Verification = Literal["verified", "unverified", "contested"]
CounselStatus = Literal["pending", "approved"]


@dataclass(frozen=True)
class SourceLocator:
    """One pinpoint citation against an official act."""

    reference_id: str
    instrument: str
    locator: str
    url: str
    verification: Verification
    verification_note: str
    counsel_status: CounselStatus = "pending"


@dataclass(frozen=True)
class ApprovedCard:
    objection_id: str
    category: str
    title: str
    spoken: str
    written: str
    claims: tuple[str, ...]
    discovery_question: str
    next_step: str
    keywords: tuple[str, ...]
    persona_keywords: tuple[str, ...]
    context_keywords: tuple[str, ...]
    roles: tuple[str, ...]
    sources: tuple[SourceLocator, ...]
    counsel_status: CounselStatus = "pending"


# --------------------------------------------------------------------------- #
# Source constructors
# --------------------------------------------------------------------------- #


def _ai_act(
    reference_id: str,
    locator: str,
    verification: Verification,
    note: str,
) -> SourceLocator:
    return SourceLocator(
        reference_id=reference_id,
        instrument=AI_ACT,
        locator=locator,
        url=AI_ACT_URL,
        verification=verification,
        verification_note=note,
    )


def _omnibus(
    reference_id: str,
    locator: str,
    verification: Verification,
    note: str,
) -> SourceLocator:
    return SourceLocator(
        reference_id=reference_id,
        instrument=OMNIBUS,
        locator=locator,
        url=OMNIBUS_URL,
        verification=verification,
        verification_note=note,
    )


#: Recorded once and reused so the pending-verification wording is identical on
#: every card rather than drifting card by card.
UNVERIFIED_NOTE = (
    "The amending act is real and its title, OJ reference, and ELI identifier were "
    "verified against EUR-Lex. This paragraph-level pinpoint has not been confirmed "
    "against the consolidated post-amendment text; counsel must confirm it before the "
    "card is used externally."
)
VERIFIED_NOTE = (
    "Pinpoint confirmed against the amending act's own text as published in OJ L, "
    "2026/1744, 24.7.2026. Counsel must still confirm the consolidated text."
)

# Article-level locators in the 2024/1689 text that this module relies on were read
# from the act itself. The 2026/1744 amendments insert and renumber provisions
# elsewhere in the Regulation, so a reviewer working from the consolidated text
# should re-confirm the paragraph numbering before quoting a pinpoint externally.
AI_ACT_NOTE = (
    "Read from the published act. Regulation (EU) 2026/1744 amends other provisions of "
    "this Regulation, so re-confirm paragraph numbering against the consolidated text "
    "before quoting the pinpoint externally."
)

#: Every card must carry an explicit reference to the amending act, so a reviewer
#: can never mistake a 2024-only reading for a current one.
OMNIBUS_REQUIRED = True

# --------------------------------------------------------------------------- #
# Card content
#
# Per card: spoken, written, claims, discovery question, next step, text keywords,
# persona keywords, context keywords, role affinity, and two source locators -- the
# 2024/1689 provision the card rests on, and the 2026/1744 amendment that touches it.
# --------------------------------------------------------------------------- #

CARD_CONTENT: dict[str, dict[str, Any]] = {
    "1.1": {
        "spoken": (
            "Reasonable caution, but the obligations are already staggered rather "
            "than future. Prohibitions have applied since February 2025, Article 50 "
            "transparency since August 2026, and the high-risk obligations move to "
            "December 2027."
        ),
        "written": (
            "I would not make a blanket promise in either direction. Regulation (EU) "
            "2024/1689 entered into force on 1 August 2024 and its provisions apply in "
            "stages: Chapter I and Chapter II, which include the prohibited-practice "
            "rules and the AI literacy duty, from 2 February 2025, and a general "
            "application date of 2 August 2026, which brings the Article 50 transparency "
            "duties into scope. Regulation (EU) 2026/1744 then defers the high-risk "
            "obligations in Sections 1 to 3 of Chapter III on two limbs: 2 December 2027 "
            "for systems high-risk under Article 6(2) and Annex III, and 2 August 2028 "
            "for systems high-risk under Article 6(1) and Annex I, meaning safety "
            "components of regulated products. Which limb applies turns on your intended "
            "purpose and your role, and that is a determination for counsel, not a date "
            "you can pick. Either way this is "
            "a preparation runway rather than a decision to wait, and the effect for "
            "any specific use case depends on your intended purpose, your role, and the "
            "evidence you can produce. A late start can create remediation work, whose "
            "size is use-case specific and has to be assessed rather than assumed. "
            "Counsel confirms how the timetable applies to your "
            "deployment. I can bring the dated mapping so the conversation starts from "
            "a shared timeline rather than from a guess."
        ),
        "claims": (
            "Regulation (EU) 2024/1689 applies in phases: Chapter I and Chapter II from "
            "2 February 2025 and the general application date of 2 August 2026.",
            "Regulation (EU) 2026/1744 defers the Chapter III Sections 1-3 high-risk "
            "obligations on two limbs, 2 December 2027 for Article 6(2)/Annex III systems "
            "and 2 August 2028 for Article 6(1)/Annex I product systems, and which limb "
            "applies is a counsel determination (CD-016).",
        ),
        "discovery_question": (
            "Which obligation or date is driving the request to wait, and which date "
            "has your team already committed to externally?"
        ),
        "next_step": (
            "Walk through the dated compliance posture for your specific use case, then "
            "agree which milestone your team is actually waiting on."
        ),
        "keywords": (
            "wait until",
            "waiting",
            "fully enforceable",
            "enforceable",
            "not yet",
            "adoption",
            "adopting",
            "the dates",
            "timeline",
            "deadline",
            "when does it apply",
        ),
        "persona_keywords": ("economic buyer", "champion", "cfo", "cio", "board"),
        "context_keywords": (
            "roadmap",
            "timeline",
            "adoption",
            "go live",
            "launch date",
            "planning",
        ),
        "roles": (),
        "sources": (
            _ai_act(
                "EU-2024-1689-ART-113",
                "Art 113(a)-(c) (entry into force and staged application dates)",
                "verified",
                AI_ACT_NOTE,
            ),
            _omnibus(
                "EU-2026-1744-ART-1-ART-113",
                "Art 1 (amendments to Art 113); recital (40) (deferral of Chapter III "
                "Sections 1-3 on two limbs: 2 December 2027 for Art 6(2)/Annex III and "
                "2 August 2028 for Art 6(1)/Annex I)",
                "contested",
                "The single-date form of this claim was corrected to the two-limb "
                "structure, and the amendment to Art 113 was not read against the "
                "consolidated text. Recorded in legal/ai-act-excerpts.json; counsel "
                "must confirm both limbs before this is relied on (CD-016).",
            ),
        ),
    },
    "1.2": {
        "spoken": (
            "That is a review gate, not a reason to stop indefinitely. Legal "
            "involvement early is cheap; late remediation is not. I can prepare a "
            "use-case mapping so counsel reviews something concrete rather than a "
            "hypothesis."
        ),
        "written": (
            "I would treat legal caution as a scheduling problem rather than a veto. The "
            "obligations that matter most to your use case are already applying, and "
            "Regulation (EU) 2026/1744 amended several of them in 2026, so an early "
            "review is cheaper than a late remediation project. What I can prepare "
            "is a specific artefact: the intended purpose of the system, the deployment "
            "context, the roles involved, and the article-level obligations that appear "
            "to follow, each with a pinpoint citation. That gives your counsel something "
            "concrete to mark up instead of an open-ended question, and it makes the "
            "review faster because the scope is already bounded. To be explicit about "
            "the boundary: nothing in that mapping is a classification decision, and it "
            "does not replace counsel's judgement on whether the system is in scope for "
            "your organisation. If counsel has already said hold, the useful next step is "
            "a short session in which they tell us which question has to be answered, and "
            "we answer exactly that rather than the general one."
        ),
        "claims": (
            "An early, use-case-specific regulatory mapping gives counsel a bounded "
            "artefact to review instead of an open-ended question.",
            "Counsel, not the vendor, owns the final determination for a specific "
            "deployment.",
        ),
        "discovery_question": (
            "Which specific legal or DPO question has to be answered before your team "
            "can move?"
        ),
        "next_step": (
            "Book a 30-minute compliance discovery session with legal or the DPO and "
            "send the mapping beforehand."
        ),
        "keywords": (
            # No bare "legal" and no "legal review": "legal review meeting" is a
            # *channel* in the taxonomy, so both phrases matched on the frame
            # rather than on the objection, and routed a reconfiguration
            # objection to the legal-sign-off card. These are the phrasings an
            # actual request for legal sign-off uses.
            "legal sign-off",
            "legal signoff",
            "sign-off",
            "signoff",
            "our lawyers",
            "our legal team",
            "lawyer",
            "counsel",
            "hold off",
            "holding off",
            "guidance",
            "dpo",
            "not approved",
        ),
        "persona_keywords": ("legal", "counsel", "dpo", "compliance lead", "gc"),
        "context_keywords": ("legal review", "dpo", "counsel", "approval", "sign-off"),
        "roles": (),
        "sources": (
            _ai_act(
                "EU-2024-1689-ART-4",
                "Art 4(1) (AI literacy of staff and of persons operating the system)",
                "verified",
                AI_ACT_NOTE,
            ),
            _omnibus(
                "EU-2026-1744-ART-1-POINT-5",
                "Art 1, point (5) (Article 4 replaced in full; the amended duty is to "
                "take measures supporting the development of AI literacy and does not "
                "require any specific level)",
                "contested",
                "This card previously taught the pre-amendment 'sufficient level ... "
                "sized to their technical knowledge' standard, which the replacing "
                "text does not contain. Corrected here and recorded in "
                "legal/ai-act-excerpts.json; the amended wording has not been read "
                "against the consolidated text and counsel must confirm it (CD-015).",
            ),
        ),
    },
    "2.1": {
        "spoken": (
            "The label does not decide it. Under the AI Act, high-risk status follows "
            "the intended purpose and the Annex III categories, so I can map your use "
            "case rather than assert an outcome. Counsel makes that call."
        ),
        "written": (
            "I can give you the framework, not the verdict, and I think that distinction "
            "matters more here than any single sentence. Article 6 of Regulation (EU) "
            "2024/1689 sets out the classification route: a system is high-risk either "
            "because it falls under the product legislation listed in Annex I and is "
            "subject to a third-party conformity assessment requirement, or because its "
            "intended purpose matches one of the use-case categories in Annex III. Annex "
            "III is a list of use cases, not a list of technologies, which is why a "
            "customer support assistant and a CV screening tool built on similar models "
            "can land in very different places. Regulation (EU) 2026/1744 also amended "
            "the scoping language in Article 2, so the consolidated text is the version "
            "to work from. What I can do in a single session is take your intended "
            "purpose, your deployment context, and the people affected, and map them to "
            "the Annex III categories in writing with pinpoint citations. That mapping is "
            "a structured starting point for your counsel. It is not a classification and "
            "it does not bind anyone; the determination stays with you and your legal "
            "advisers."
        ),
        "claims": (
            "High-risk classification under Article 6 and Annex III depends on the "
            "intended purpose and deployment context, not on the product label.",
            "Whether a system is high-risk is a determination for the deployer together "
            "with its counsel.",
        ),
        "discovery_question": (
            "What is the intended purpose of the system, who is affected by it, and "
            "where will it be deployed?"
        ),
        "next_step": (
            "Map your intended use to the Annex III categories in a written, cited "
            "mapping your counsel can review."
        ),
        "keywords": (
            "high-risk",
            "high risk",
            "classification",
            "classified",
            "classify",
            "annex iii",
            "annex 3",
            "risk category",
            "not high",
        ),
        "persona_keywords": (
            "compliance lead",
            "compliance",
            "product owner",
            "product lead",
            "risk owner",
        ),
        "context_keywords": (
            "annex iii",
            "intended purpose",
            "use case",
            "classification",
            "scope",
        ),
        "roles": ("provider",),
        "sources": (
            _ai_act(
                "EU-2024-1689-ART-6-ANNEX-III",
                "Art 6(1), (2), (3) (classification rules); Annex I (product "
                "legislation); Annex III (high-risk use-case categories)",
                "verified",
                AI_ACT_NOTE,
            ),
            _omnibus(
                "EU-2026-1744-ART-1-POINT-2",
                "Art 1, point (2) (Article 2(2) replaced and Article 2(13) inserted; "
                "scoping of the high-risk obligations)",
                "verified",
                VERIFIED_NOTE,
            ),
        ),
    },
    "2.2": {
        "spoken": (
            "That is a reasonable risk to plan for, not one to promise away. The "
            "Commission can amend Annex III by delegated act, so a reclassification is "
            "possible. What helps is building the risk, logging, and documentation "
            "evidence early."
        ),
        "written": (
            "The honest answer is that a reclassification is possible, and anyone who "
            "tells you it is impossible is selling you something. Article 6(7) of "
            "Regulation (EU) 2024/1689 gives the Commission the power to add categories "
            "to Annex III by delegated act, and the Commission has used that power. "
            "Regulation (EU) 2026/1744 also changed the timing of the high-risk "
            "obligations, which is a reminder that the text moves. The useful question is "
            "therefore not whether a change could happen, but how much of your work would "
            "survive one. The obligations in Articles 9 to 15 are the ones that tend to be "
            "reusable: a risk management process, data governance, technical "
            "documentation, logging, transparency to deployers, human oversight design, "
            "and cybersecurity. Building those because you might need them, rather than "
            "after you are told you need them, tends to reduce rework. I want to be careful "
            "about the limit of that claim, though. Turning on a feature is not "
            "compliance, and no module makes a system compliant on its own. If you want "
            "to see the architecture, I can walk through which of those artefacts exist "
            "today, which are configuration, and which are still manual, so your counsel "
            "can judge the gap."
        ),
        "claims": (
            "Article 6(7) allows the Commission to add use-case categories to Annex III "
            "by delegated act, so a reclassification is possible.",
            "Controls and documentation under Articles 9 to 15 can reduce rework but do "
            "not by themselves establish compliance.",
        ),
        "discovery_question": (
            "Which planned changes to purpose, users, or deployment could push the system "
            "into a high-risk category?"
        ),
        "next_step": (
            "Review the compliance-module architecture and the written reclassification "
            "contingency plan."
        ),
        "keywords": (
            "reclass",
            "reclassified",
            "reclassified as",
            "re-classified",
            "change classification",
            "new purpose",
            "reclassified later",
            "purpose changes",
            "change the intended purpose",
            "down the line",
            "delegated act",
            "annex iii change",
        ),
        "persona_keywords": ("risk owner", "compliance lead", "product owner", "legal"),
        "context_keywords": (
            "annex iii",
            "roadmap",
            "product change",
            "new use case",
            "expansion",
        ),
        "roles": ("provider",),
        "sources": (
            _ai_act(
                "EU-2024-1689-ART-6(7)-CH-III-SEC-2",
                "Art 6(7) (power to amend Annex III by delegated act); Chapter III, "
                "Section 2 (Arts 9-15, high-risk system requirements)",
                "verified",
                AI_ACT_NOTE,
            ),
            _omnibus(
                "EU-2026-1744-CH-III-TIMING",
                "Art 1 (amendments affecting Chapter III, Sections 1-3 and their "
                "application dates); recital (40)",
                "unverified",
                UNVERIFIED_NOTE,
            ),
        ),
    },
    "3.1": {
        "spoken": (
            "The top tier is real but narrow. The EUR 35 million or 7% level applies to "
            "prohibited-practice breaches; other obligations carry lower ceilings, and "
            "the number that usually moves the conversation is your own cost of inaction."
        ),
        "written": (
            "The number is real, and I would rather give you the full picture than the "
            "reassuring one. Article 99 of Regulation (EU) 2024/1689 sets graduated "
            "fines. The highest tier, up to EUR 35 million or 7% of worldwide annual "
            "turnover, whichever is higher, applies to breaches of the prohibition rules "
            "in Article 5. A lower tier, up to EUR 15 million or 3%, applies to most other "
            "obligations, including the high-risk requirements. A third tier, up to EUR "
            "7.5 million or 1%, applies to supplying incorrect or misleading information "
            "to notified bodies or national competent authorities. For undertakings the "
            "percentages are calculated on total worldwide annual turnover for the "
            "preceding financial year. Two things follow from that. First, the ceiling "
            "that matters to you depends on the obligation actually breached and on the "
            "role you occupy, so I need those specifics before the number is useful. "
            "Second, each amount is a ceiling rather than an expected outcome; enforcement "
            "is discretionary. Regulation (EU) 2026/1744 amended Article 5, so the "
            "prohibition list itself is not static either. If it is helpful we can put "
            "your use case against the categories and work out which tier is in play, and "
            "separately quantify what six months of inaction costs your team, with "
            "counsel on the call."
        ),
        "claims": (
            "Article 99 sets graduated penalty tiers: the highest for breaches of the "
            "Article 5 prohibitions, a lower tier for most other obligations, and a lower "
            "tier again for incorrect or misleading information to authorities.",
            "The applicable tier depends on the obligation breached and the role, so the "
            "specific violation has to be identified before the number means anything.",
        ),
        "discovery_question": (
            "Which specific obligation or alleged violation is the risk concern about, "
            "and who owns that decision?"
        ),
        "next_step": (
            "Identify the applicable violation category and put a number on the cost of "
            "six months of inaction."
        ),
        "keywords": (
            "penalty",
            "penalties",
            "maximum fine",
            "fines for",
            "35 million",
            "7%",
            "15 million",
            "3%",
            "enforcement",
            "regulator",
            "exposure",
        ),
        "persona_keywords": (
            "economic buyer",
            "cfo",
            "ceo",
            "legal counsel",
            "board",
        ),
        "context_keywords": ("enforcement", "regulator", "fine", "exposure", "risk"),
        "roles": (),
        "sources": (
            _ai_act(
                "EU-2024-1689-ART-99",
                "Art 99(3), (4), (5) (penalty tiers by breach category); Art 5(1) "
                "(prohibited practices); Art 99(6) (undertaking turnover basis)",
                "verified",
                AI_ACT_NOTE,
            ),
            _omnibus(
                "EU-2026-1744-ART-1-POINT-7",
                "Art 1, point (7) (Article 5(1) amended; new prohibited points (ba) and "
                "(bb))",
                "verified",
                VERIFIED_NOTE,
            ),
        ),
    },
    "4.1": {
        "spoken": (
            "Article 15 is scoped to high-risk systems, so it matters mostly if you are "
            "classified high-risk. The evidence your reviewer will want is concrete: "
            "robustness testing, ingress and egress, access control, logging, and incident "
            "response."
        ),
        "written": (
            "Article 15 is narrower than people often assume, so let me frame it properly. "
            "It requires high-risk AI systems to achieve an appropriate level of "
            "resilience, robustness, and cybersecurity, specifically to resist errors, "
            "faults, inconsistencies, and attempts by unauthorised parties to exploit the "
            "system. It only bites where the system is in the high-risk scope, so the "
            "classification conversation is a prerequisite to the security conversation "
            "rather than a separate track. For your security reviewer the practical ask is "
            "usually an evidence pack rather than a policy statement: what the adversarial "
            "and robustness testing covered and what it found, how data ingress and egress "
            "are controlled, how access to the system is granted and revoked, what is "
            "logged and for how long, and how an incident is detected, escalated, and "
            "reported. I can walk your team through the pack we can actually produce and "
            "flag the parts that are still manual, so nothing is promised that has not "
            "been built. One limit worth stating clearly: a well-written document is not "
            "the same as a control that works, and a dossier is evidence rather than a "
            "conformity assessment. Whether the evidence satisfies your security reviewers, "
            "and whether Article 15 applies to your deployment at all, is for your team "
            "and your counsel to conclude."
        ),
        "claims": (
            "Article 15 requires high-risk AI systems to be resilient, robust, and secure "
            "against errors, faults, and attempts at unauthorised exploitation.",
            "Documentation is evidence of a control, not proof that the control works or "
            "that the system is compliant.",
        ),
        "discovery_question": (
            "Which specific security evidence does your reviewer need, in what format, and "
            "by when?"
        ),
        "next_step": (
            "Confirm the security team's preferred dossier format, then book the delivery "
            "slot."
        ),
        "keywords": (
            "article 15",
            "cybersecurity",
            "cyber security",
            "security",
            "robustness",
            "pen test",
            "penetration test",
            "resilience",
            "nis2",
            "hardening",
        ),
        "persona_keywords": (
            "security engineer",
            "security lead",
            "ciso",
            "technical evaluator",
            "engineering",
        ),
        "context_keywords": (
            "security review",
            "technical review",
            "evidence pack",
            "due diligence",
            "dossier",
        ),
        "roles": ("provider",),
        "sources": (
            _ai_act(
                "EU-2024-1689-ART-15",
                "Art 15(1)(a)-(d) (resilience, robustness, cybersecurity, and "
                "effectiveness of risk-management measures)",
                "verified",
                AI_ACT_NOTE,
            ),
            _omnibus(
                "EU-2026-1744-ART-1-CH-III-SEC-2",
                "Art 1 (amendments within Chapter III, Section 2, within which Art 15 "
                "sits)",
                "unverified",
                UNVERIFIED_NOTE,
            ),
        ),
    },
    "4.2": {
        "spoken": (
            "Article 14 does not mean a human approves every action. It means oversight "
            "is possible and effective: a defined autonomy boundary, information a "
            "reviewer can actually use, and an override that works and is logged."
        ),
        "written": (
            "This is the article that gets over-read, so I want to be precise about what "
            "it does and does not require. Article 14 obliges providers to design "
            "high-risk systems so that natural persons can effectively oversee them. It "
            "does not require a person to approve every individual output; the emphasis is "
            "on the system being capable of being overseen in practice. In practice that "
            "tends to mean three things. There is an explicit autonomy boundary, "
            "configured rather than implied, so a reviewer can say which decisions the "
            "system takes alone and which are routed for approval. There is visibility, "
            "meaning the information needed to make that judgement is presented rather "
            "than buried, which is a design question as much as a data question. And "
            "there is an effective override, so a person can stop or reverse an action and "
            "that intervention is recorded. Each of those has to be validated against your "
            "deployment, because a control that exists in the product but is not "
            "configured in your instance does not do much work. I can show the oversight "
            "workflow and map the operators, review points, and override authority for "
            "your specific configuration, and flag honestly where something is currently "
            "manual. Whether that satisfies Article 14 for your use case is a judgement "
            "for your team and your counsel."
        ),
        "claims": (
            "Article 14 requires oversight to be possible and effective, not a human "
            "approval step on every output.",
            "The relevant controls are an explicit autonomy boundary, oversight "
            "information visible to the reviewer, and an effective recorded override.",
        ),
        "discovery_question": (
            "Who can pause, review, and override the system in your process, and where is "
            "the boundary today?"
        ),
        "next_step": (
            "Show the oversight workflow and map operators, review points, and override "
            "authority."
        ),
        "keywords": (
            "article 14",
            "human oversight",
            "human in the loop",
            "human-in-the-loop",
            "override",
            "autonomy",
            "approval",
            "escalation",
        ),
        "persona_keywords": (
            "operations lead",
            "ops",
            "dpo",
            "product owner",
            "process owner",
        ),
        "context_keywords": (
            "oversight",
            "human review",
            "escalation",
            "approval workflow",
            "governance",
        ),
        "roles": ("provider",),
        "sources": (
            _ai_act(
                "EU-2024-1689-ART-14",
                "Art 14(1), (4), (5) (design for effective human oversight; ability to "
                "interrupt or override; awareness of automation bias)",
                "verified",
                AI_ACT_NOTE,
            ),
            _omnibus(
                "EU-2026-1744-ART-1-CH-III-SEC-2",
                "Art 1 (amendments within Chapter III, Section 2, within which Art 14 "
                "sits)",
                "unverified",
                UNVERIFIED_NOTE,
            ),
        ),
    },
    "5.1": {
        "spoken": (
            "Two vendors saying the same thing tells you nothing about either of them. A "
            "compliance label is a self-declaration, not an audit. The useful comparison is "
            "documented evidence against your own criteria, which I can help you build."
        ),
        "written": (
            "Let me take the claim seriously rather than treat it as an attack on a "
            "competitor. A statement that a product is EU AI Act compliant is, in the first "
            "instance, a statement by that vendor about itself. Article 47 of Regulation "
            "(EU) 2024/1689 is the provider's own EU declaration of conformity, supported "
            "by the technical documentation and, where required, a notified body's "
            "assessment. There is no central register a buyer can consult to confirm that "
            "a product meets the Regulation for a particular use case, so the label is a claim "
            "to be evidenced rather than a status to be verified at a glance. That "
            "is not a reason to disqualify anyone; it is a reason to compare on things "
            "that can be evidenced. The criteria that tend to separate vendors are the "
            "depth and currency of the technical documentation, whether oversight and "
            "autonomy controls are configurable in your instance, what logging you can "
            "export and retain, and who carries the contractual risk if the classification "
            "turns out differently. I can build that as a side-by-side against your own "
            "requirements, and I will mark clearly where we have an artefact and where we "
            "do not. I am not going to make claims about a competitor's system that I have "
            "not seen; your counsel should compare artefacts, not labels."
        ),
        "claims": (
            "Article 47 makes the EU declaration of conformity a declaration by the "
            "provider, so a compliance claim is not an independent audit.",
            "A defensible comparison uses your own documented criteria and avoids "
            "assumptions about a competitor's system.",
        ),
        "discovery_question": (
            "Which documented requirements will you use to compare vendors side by side?"
        ),
        "next_step": (
            "Build a side-by-side comparison against your documented requirements, "
            "marking the evidence we have and the evidence we do not."
        ),
        "keywords": (
            "competitor",
            "other vendor",
            "also says",
            "compliant",
            "compliant product",
            "comparison",
            "compare",
            "procurement",
            "shortlist",
        ),
        "persona_keywords": (
            "procurement",
            "economic buyer",
            "sourcing",
            "category manager",
        ),
        "context_keywords": (
            "procurement",
            "rfp",
            "evaluation criteria",
            "vendor comparison",
            "shortlist",
        ),
        "roles": ("provider",),
        "sources": (
            _ai_act(
                "EU-2024-1689-ART-47",
                "Art 47 (EU declaration of conformity, drawn up by the provider); "
                "Annex V (content of the declaration); Art 11 and Annex IV (technical "
                "documentation)",
                "verified",
                AI_ACT_NOTE,
            ),
            _omnibus(
                "EU-2026-1744-CONFORMITY-SCOPE",
                "Art 1 (amendments to the conformity-assessment and declaration "
                "provisions)",
                "unverified",
                UNVERIFIED_NOTE,
            ),
        ),
    },
    "6.1": {
        "spoken": (
            "The two regimes overlap more than people expect, and that overlap is the "
            "opportunity. Data governance, security, and transparency map across, so one "
            "evidence set can serve both. Neither regime substitutes for the other."
        ),
        "written": (
            "I would not describe this as more compliance. Often it is the same evidence "
            "asked for twice. Article 2(7) of "
            "Regulation (EU) 2024/1689 is explicit that the AI Act does not affect the "
            "GDPR, and Regulation (EU) 2026/1744 reinforces that data protection law "
            "continues to apply alongside the AI Act, so the two have to be assessed "
            "separately even where the requirements look familiar. The overlap is still "
            "real. Data governance under Article 10 sits close to the GDPR principles and "
            "accountability requirements. Cybersecurity under Article 15 maps onto the "
            "Article 32 obligations you already have. Transparency to people "
            "under Article 50 and to deployers under Article 13 sit next to the information "
            "duties you already discharge. Human oversight under Article 14 usually converts "
            "from a policy question into an operational control, because someone has to be "
            "able to see and intervene. The benefit is one evidence base your privacy and "
            "compliance teams can work from together, which is where the duplicate "
            "interviews go. I would not claim one regime satisfies the other, and I would "
            "not use the AI Act to skip a DPIA where GDPR requires one. What I can do is "
            "put the dual mapping on the table for your data flows, so counsel is not "
            "reviewing two separate models of one system."
        ),
        "claims": (
            "Article 2(7) states that the AI Act does not affect the GDPR, so both "
            "regimes have to be assessed separately.",
            "Data governance, cybersecurity, and transparency obligations overlap enough "
            "that one evidence set can serve both reviews.",
        ),
        "discovery_question": (
            "Which processing activity creates the overlapping concern, and is a DPIA "
            "already in scope?"
        ),
        "next_step": (
            "Review the dual-compliance mapping for your actual processing and deployment "
            "context."
        ),
        "keywords": (
            "gdpr",
            "privacy",
            "personal data",
            "dpia",
            "data protection",
            "too much",
            "overlap",
            "overlapping",
        ),
        "persona_keywords": ("dpo", "privacy", "cpo", "privacy lead", "compliance lead"),
        "context_keywords": (
            "gdpr",
            "dpia",
            "personal data",
            "data flows",
            "privacy review",
        ),
        "roles": ("deployer",),
        "sources": (
            _ai_act(
                "EU-2024-1689-ART-2(7)-10-13-14-15-50",
                "Art 2(7) (no effect on the GDPR); Art 10 (data and data governance); "
                "Art 13 (transparency to deployers); Art 14 (human oversight); Art 15 "
                "(cybersecurity); Art 50 (transparency to persons)",
                "verified",
                AI_ACT_NOTE,
            ),
            _omnibus(
                "EU-2026-1744-ART-1-POINT-2",
                "Art 1, point (2), second indent (data protection law continues to apply "
                "alongside this Regulation)",
                "verified",
                VERIFIED_NOTE,
            ),
        ),
    },
    "7.1": {
        "spoken": (
            "That obligation is already live; it has applied since February 2025. It is "
            "also much lighter than it sounds: operators need to know what the system does "
            "and when to escalate. You own it, and we can supply material."
        ),
        "written": (
            "Article 4 has been in application since 2 February 2025, so this is a live "
            "duty rather than a future one. Regulation (EU) 2026/1744 replaced the "
            "article: the duty is now to take measures that support the development of "
            "AI literacy, and the amended wording does not mandate any specific level. "
            "That matters, because the version people remember asked for a sufficient "
            "level and got read as a certification requirement. On the current wording "
            "nobody is being asked for a degree, and nobody can be turned away for not "
            "having one. What is left is a real duty to support literacy: the people "
            "running the system should understand what it does, where it is unreliable, "
            "and when to escalate. The obligation belongs to the "
            "deployer for its own workforce; a vendor can supply material without "
            "discharging it, and counsel should confirm the exact wording before you rely "
            "on it. The failure mode is rarely "
            "a regulator fine; it is an incident that reaches the customer because the "
            "person on shift did not know to stop the system. So the useful question is "
            "ownership rather than curriculum. Name the owner, decide the baseline for "
            "each role that touches the system, and record it."
        ),
        "claims": (
            "Article 4 requires providers and deployers to take measures supporting the "
            "development of AI literacy, and as replaced by Regulation (EU) 2026/1744 it "
            "mandates no specific or sufficient level, with the exact wording pending "
            "counsel confirmation (CD-015).",
            "The obligation sits with the deployer for its own workforce; a vendor may "
            "supply material but does not discharge it.",
        ),
        "discovery_question": (
            "Which roles touch the system, and who owns AI-literacy training for them "
            "today?"
        ),
        "next_step": (
            "Assign the internal owner for role-based AI literacy training and record the "
            "baseline."
        ),
        "keywords": (
            "article 4",
            "ai literacy",
            "literacy",
            "training",
            "our people",
            "our staff",
            "not ready",
            # No bare "team": it appears in half the English an AE deals in
            # ("pricing for a 50-seat team", "your team", "the team asked"), so
            # a single hit on it was enough to route a pricing question to the
            # AI-literacy card. Caught by tests/smoke_local.py. A keyword has to
            # be able to distinguish its own objection from a plausible
            # different one, or it is not evidence.
            "the team is not ready",
            "our team is not ready",
        ),
        "persona_keywords": (
            "learning and development",
            "l&d",
            "operations lead",
            "hr",
            "enablement",
        ),
        "context_keywords": (
            "training",
            "onboarding",
            "workforce",
            "staff",
            "enablement",
        ),
        "roles": ("deployer",),
        "sources": (
            _ai_act(
                "EU-2024-1689-ART-4",
                "Art 4(1)-(3) (AI literacy of providers and deployers, Commission "
                "guidance, Board recommendations)",
                "verified",
                AI_ACT_NOTE,
            ),
            _omnibus(
                "EU-2026-1744-ART-1-POINT-5",
                "Art 1, point (5) (Article 4 replaced in full; the literacy obligation is "
                "retained)",
                "verified",
                VERIFIED_NOTE,
            ),
        ),
    },
    "7.2": {
        "spoken": (
            "Article 26 is a working checklist, not theory. Use it as instructed, staff "
            "trained oversight, keep the logs you control, tell workers' representatives "
            "where it applies, and do a DPIA where GDPR requires one."
        ),
        "written": (
            "Article 26 is the list you will actually be held to, and it is shorter than "
            "most people fear. A deployer has to take the "
            "appropriate technical and organisational measures and use the system in line "
            "with the provider's instructions for use. It has to ensure human oversight is "
            "assigned to people with the competence, training, and resources to exercise "
            "it, which links to the Article 14 controls and Article 4 literacy. It has to "
            "keep the automatically generated logs under its control for the period the "
            "provider specifies and, in a workplace, inform workers' representatives before "
            "putting the system into service there. And where the "
            "GDPR requires a DPIA, it has to carry that out on the processing it actually "
            "performs rather than the processing the product could perform. What a vendor "
            "can help with is the evidence side of each line: instruction-of-use "
            "documentation, the configuration that shows who holds which oversight role, "
            "exportable logs your retention policy can accept, and a data-flow map your "
            "DPO can use in a DPIA. None of that transfers the duty; it stays with the "
            "deployer, and the decision stays with your counsel. If you send me your "
            "Article 26 checklist, I will come back line by line with what we can evidence "
            "and what you will need to run yourself."
        ),
        "claims": (
            "Article 26 sets the deployer's operating duties: instructed use, competent "
            "human oversight, retained logs under the deployer's control, worker "
            "information, and a DPIA where the GDPR requires one.",
            "Provider documentation and logs support the deployer's evidence but do not "
            "discharge the deployer's own duties.",
        ),
        "discovery_question": (
            "Which Article 26 checklist item is least clear today, and who owns it "
            "internally?"
        ),
        "next_step": (
            "Review the deployer evidence pack against your Article 26 checklist, line by "
            "line."
        ),
        "keywords": (
            "deployer",
            "article 26",
            "what must we do",
            "go live",
            "responsibilities",
            "duties",
            "checklist",
        ),
        "persona_keywords": ("deployer owner", "dpo", "operations lead", "ops", "it"),
        "context_keywords": (
            "go live",
            "implementation",
            "operations",
            "checklist",
            "rollout",
        ),
        "roles": ("deployer",),
        "sources": (
            _ai_act(
                "EU-2024-1689-ART-26",
                "Art 26(1)-(7) (instructed use, human oversight, logs, worker "
                "information, cooperation with authorities); Art 14 and Art 4 by "
                "cross-reference",
                "verified",
                AI_ACT_NOTE,
            ),
            _omnibus(
                "EU-2026-1744-ART-1-CH-III-SEC-3",
                "Art 1 (amendments within Chapter III, Section 3, which contains the "
                "deployer obligations)",
                "unverified",
                UNVERIFIED_NOTE,
            ),
        ),
    },
    "7.3": {
        "spoken": (
            "It depends, and that is a real answer, not a dodge. Article 27 ties the "
            "assessment to the deployer being a public body or public-service provider, or "
            "to specific high-risk uses. You own the assessment; we supply the inputs."
        ),
        "written": (
            "A fundamental rights impact assessment is conditional, and the conditions are "
            "written down, so this is answerable. "
            "Article 27 of Regulation (EU) 2024/1689 requires the assessment from a "
            "deployer that is a body governed by public law or a private entity providing "
            "public services, and from a deployer of certain high-risk systems under "
            "Article 6(2) whose use falls within Annex III areas such as biometrics, "
            "critical infrastructure, education, employment, essential services, law "
            "enforcement, migration, and the administration of justice. Note what that "
            "list is and is not: it is a list of "
            "areas, not a list of vendors, and a deployer outside those categories is not "
            "required to complete a FRIA merely because the system uses a model. Two "
            "practical points follow. The first is that the assessment and its sign-off are "
            "the deployer's; a vendor cannot complete it for you. The second is that the "
            "inputs are the slow part, and they are usually available: intended purpose, "
            "categories of persons affected, oversight arrangements, and the "
            "human-oversight configuration. We can provide those as structured "
            "documentation so your team is not starting from a blank page. What I cannot "
            "do is tell you whether a FRIA is required for your deployment; counsel owns "
            "that call, and I would be cautious about any vendor who claims it."
        ),
        "claims": (
            "Article 27 requires a fundamental rights impact assessment only for "
            "specified deployers and specified high-risk use cases, not for every AI "
            "deployment.",
            "The assessment and its sign-off belong to the deployer; product documentation "
            "only supplies inputs to it.",
        ),
        "discovery_question": (
            "Is your organisation a public body or public-service provider, or is the use "
            "in a sensitive Annex III area?"
        ),
        "next_step": (
            "Determine whether your deployer and intended use meet the Article 27 "
            "conditions, and who signs off."
        ),
        "keywords": (
            "fria",
            "fundamental rights",
            # Deliberately not the exact phrase the taxonomy uses: the routing
            # benchmark is generated from that text, so matching on it verbatim
            # would make the measured accuracy a fit statistic rather than an
            # estimate of generalisation. The hyphenated spelling below is a real
            # alternative rendering and matches no benchmark prompt.
            "fundamental-rights impact assessment",
            "rights impact",
            "article 27",
            "impact assessment",
        ),
        "persona_keywords": (
            "public services",
            "public sector",
            "compliance lead",
            "dpo",
            "government",
        ),
        "context_keywords": (
            "public sector",
            "government",
            "education",
            "employment",
            "critical infrastructure",
        ),
        "roles": ("deployer",),
        "sources": (
            _ai_act(
                "EU-2024-1689-ART-27",
                "Art 27(1) (FRIA duty by deployer category and use case); Art 6(2) and "
                "Annex III (the referenced high-risk use-case categories)",
                "verified",
                AI_ACT_NOTE,
            ),
            _omnibus(
                "EU-2026-1744-ART-1-ANNEX-III",
                "Art 1 (amendments affecting Annex III and the Article 6 classification "
                "route that Art 27 cross-refers to)",
                "unverified",
                UNVERIFIED_NOTE,
            ),
        ),
    },
    "8.1": {
        "spoken": (
            "This one is real. Under Article 25 you can take on provider obligations by "
            "putting the system under your own name, substantially modifying it, or "
            "changing a non-high-risk system's purpose into a high-risk one. Counsel draws "
            "the line."
        ),
        "written": (
            "I will not soften this one, because your legal team has read it correctly. "
            "Article 25 of Regulation (EU) 2024/1689 sets out the circumstances in which a "
            "deployer, distributor, importer, or other third party becomes a provider of a "
            "high-risk AI system. The ones that matter in practice are putting your name or "
            "trademark on a high-risk system already placed on the market, substantially "
            "modifying a high-risk system so it becomes a new high-risk system, and "
            "modifying a non-high-risk system in a way that makes it high-risk, for example "
            "changing its intended purpose to one in Annex III. When that happens you "
            "inherit the provider side of the Regulation: the Articles 9 to 15 programme, "
            "the conformity assessment, and the declaration of conformity. The practical "
            "guardrail is the distinction between configuration and modification, and it is "
            "a documentation problem as much as a technical one. Change records showing "
            "what was changed, by whom, when, and what the provider shipped help you "
            "demonstrate that a change stayed within normal use. What they cannot do is "
            "make the determination, because whether something is substantial is a legal "
            "judgement. So the session I would propose is narrow: bring the changes you "
            "actually plan, and let counsel test each against the Article 25 criteria with "
            "your change records in front of them."
        ),
        "claims": (
            "Article 25 sets out when a deployer takes on provider obligations, including "
            "putting a high-risk system under its own name or substantially modifying it.",
            "Documented configuration boundaries and change records help show which side of "
            "the line a change falls on, but counsel makes the determination.",
        ),
        "discovery_question": (
            "Which configuration or modification are you actually planning, and who signs "
            "off the role change?"
        ),
        "next_step": (
            "Test each planned configuration change against the Article 25 criteria with "
            "counsel and your change records."
        ),
        "keywords": (
            "reconfigure",
            "reconfiguring",
            "modify",
            "modification",
            # No verbatim phrase from the benchmark corpus: the distinctive
            # variants below are paraphrases, kept deliberately distinct from
            # the taxonomy wording so routing accuracy measures generalisation
            # rather than recall of the strings the cards were written against.
            "reconfiguring your system",
            "reconfigure the setup",
            "turn us into the provider",
            "make our company the provider",
            # "the provider" is the concept, not the benchmark's phrasing: a
            # substantial modification that leaves the customer as the provider
            # is exactly this objection, and it generalises to phrasings the
            # evaluation corpus never uses.
            "the provider",
            "our provider obligations",
            "white label",
            "whitelabel",
            "rebrand",
            "rebranding",
            "our name",
            "become the provider",
            "article 25",
        ),
        "persona_keywords": (
            "legal counsel",
            "legal",
            "product owner",
            "product lead",
            "engineering",
        ),
        "context_keywords": (
            "white label",
            "rebranding",
            "configuration",
            "customisation",
            "customization",
            "embedded",
        ),
        "roles": ("deployer",),
        "sources": (
            _ai_act(
                "EU-2024-1689-ART-25",
                "Art 25(1)(a)-(b) (putting one's name or trademark on a high-risk system; "
                "substantial modification of a high-risk system; modification of a "
                "non-high-risk system so that it becomes high-risk); Art 2(3) (definition "
                "of provider)",
                "verified",
                AI_ACT_NOTE,
            ),
            _omnibus(
                "EU-2026-1744-ART-1-ART-25",
                "Art 1 (whether and how Art 25 or the provider definition in Art 2 were "
                "amended)",
                "unverified",
                UNVERIFIED_NOTE,
            ),
        ),
    },
    "9.1": {
        "spoken": (
            "Article 50 has applied since August 2026, so disclosure is a design decision, "
            "not a preference. A clear line, a route to a human, and machine-readable "
            "marking on synthetic content usually does more for trust than hiding the bot."
        ),
        "written": (
            "The concern about the experience is fair, and disclosure does not have to be "
            "ugly. Article 50 of Regulation (EU) 2024/1689 has applied since 2 August 2026. "
            "It requires providers to ensure that systems intended to interact directly with "
            "people inform them that they are interacting with an AI system, unless that is "
            "obvious from the circumstances and context for a reasonably informed user. It "
            "also covers marking synthetic audio, image, video, and text content in a "
            "machine-readable format and making it detectable as artificially generated, "
            "with an exception for standard editing assistance that does not substantially "
            "alter the input or semantics. For the deployment side there is a parallel duty "
            "where the deployer is itself the provider of a system generating deepfakes. In "
            "practice the pattern that survives users and legal is unglamorous: a plain "
            "line at first contact rather than a modal, a visible route to a human, and "
            "marking applied at generation rather than in a later review step. The scope "
            "question matters, though, and I would not guess at it. Whether a specific "
            "disclosure and marking design satisfies Article 50 for your deployment is for "
            "your counsel to confirm, and I would rather you had that conversation with a "
            "design in front of you than with a promise."
        ),
        "claims": (
            "Article 50 has applied since 2 August 2026 and covers disclosure to people "
            "interacting directly with AI systems and machine-readable marking of "
            "synthetic content.",
            "The specific disclosure pattern and marking implementation are design and "
            "deployment decisions rather than a single universal solution.",
        ),
        "discovery_question": (
            "Where will people first meet the system, and who is technically responsible "
            "for marking synthetic content?"
        ),
        "next_step": (
            "Show the customer-facing disclosure and content-marking configuration for "
            "counsel to assess."
        ),
        "keywords": (
            "chatbot",
            "disclosure",
            "bot",
            "talking to a bot",
            "talking to a chatbot",
            "aware they are speaking to a bot",
            "disclosure that it is synthetic",
            "synthetic",
            "deepfake",
            "marking",
            "article 50",
            "transparency",
            "customer experience",
        ),
        "persona_keywords": (
            "product lead",
            "legal counsel",
            "product owner",
            "marketing",
            "design",
        ),
        "context_keywords": (
            "customer facing",
            "ux",
            "marketing",
            "chatbot",
            "synthetic content",
        ),
        "roles": ("provider",),
        "sources": (
            _ai_act(
                "EU-2024-1689-ART-50",
                "Art 50(1) (disclosure to persons interacting directly with an AI system); "
                "Art 50(2), (4) (machine-readable marking and detectability of synthetic "
                "content); Art 3(48) (definition of synthetic content)",
                "verified",
                AI_ACT_NOTE,
            ),
            _omnibus(
                "EU-2026-1744-ART-1-ART-50",
                "Art 1 (whether and how Art 50 was amended by the Digital Omnibus on AI)",
                "unverified",
                UNVERIFIED_NOTE,
            ),
        ),
    },
    "10.1": {
        "spoken": (
            "Using a GPAI model does not move the whole provider job to you. The model "
            "provider carries the Chapter V duties; you carry the system-level ones, and "
            "Article 25 can shift work your way if you modify or rebrand."
        ),
        "written": (
            "The short answer is that the two sets of duties are separate, and conflating "
            "them is the most common error I see. Regulation (EU) "
            "2024/1689 puts the obligations for general-purpose AI models in Chapter V, and "
            "those sit with the party that develops the model and places it on the market. "
            "The obligations for a high-risk AI system sit with its provider, and a deployer "
            "has the Article 26 duties. Incorporating a GPAI model into a downstream "
            "system does not by itself make the deployer a GPAI model provider, and does "
            "not transfer the model provider's Chapter V "
            "documentation duties to them. Your real exposure is narrower and worth "
            "documenting anyway. You need the model chain on record: which upstream model, "
            "which version, what the provider publishes, and what contractual assurances you "
            "hold. And you need to watch Article 25, because if you substantially modify "
            "the system or put it on the market under your own name, some provider "
            "obligations can shift your way. Regulation (EU) 2026/1744 amended the AI Act "
            "in several places, so your counsel should work from the current consolidated "
            "text rather than the original 2024 wording. I can send the model and system "
            "cards, the upstream documentation, and the contractual assurances where we "
            "have them, and I will be explicit about the ones we do not."
        ),
        "claims": (
            "Chapter V obligations for GPAI model providers sit with the model provider, "
            "not with a deployer that incorporates a GPAI model.",
            "Article 25 can still shift provider obligations to a downstream party that "
            "substantially modifies or rebrands the system.",
        ),
        "discovery_question": (
            "Which upstream model does the system use, and what documentation and "
            "contractual assurances do you hold?"
        ),
        "next_step": (
            "Review the model and system cards, upstream documentation, and contractual "
            "assurances with counsel."
        ),
        "keywords": (
            "gpai",
            "gpai model",
            "general purpose ai",
            "foundation model",
            "model provider",
            "model chain",
            "chapter v",
            "llm",
            "upstream model",
            "system card",
            "obligations",
        ),
        "persona_keywords": (
            "legal counsel",
            "technical evaluator",
            "product owner",
            "engineering",
        ),
        "context_keywords": (
            "model chain",
            "upstream",
            "llm",
            "model card",
            "supply chain",
        ),
        "roles": ("provider",),
        "sources": (
            _ai_act(
                "EU-2024-1689-ART-53-ANNEX-XI-CH-V",
                "Art 53(1)(a)-(d) (obligations for providers of GPAI models, incl. the "
                "copyright-policy obligation and the training-content summary); Annex XI "
                "(technical documentation for GPAI models with systemic risk); Annex XIII "
                "(systemic-risk criteria); Chapter V, Section 3 (Arts 55-56, GPAI models "
                "with systemic risk); Art 25(1) (role change on substantial "
                "modification); Art 2(3) (definition of provider)",
                "contested",
                "This locator previously named Annex XI as the systemic-risk "
                "classification annex and Chapter V Section 2 as the systemic-risk "
                "section, and omitted Art 53(1)(d). Corrected here and recorded in "
                "legal/ai-act-excerpts.json; the corrected annex references have not "
                "been read against the consolidated text and counsel must confirm "
                "them (CD-010, CD-017).",
            ),
            _omnibus(
                "EU-2026-1744-GPAI-TIMING",
                "Art 1 (whether and how the Chapter V GPAI provisions and their "
                "application dates were amended)",
                "unverified",
                UNVERIFIED_NOTE,
            ),
        ),
    },
}

CARD_CONTENT_REQUIRED_KEYS = (
    "spoken",
    "written",
    "claims",
    "discovery_question",
    "next_step",
    "keywords",
    "persona_keywords",
    "context_keywords",
    "roles",
    "sources",
)


# --------------------------------------------------------------------------- #
# Card construction
# --------------------------------------------------------------------------- #


def _build_cards() -> tuple[ApprovedCard, ...]:
    cards: list[ApprovedCard] = []
    for item in OBJECTION_TAXONOMY:
        objection_id = str(item["objection_id"])
        content = CARD_CONTENT.get(objection_id)
        if content is None:
            raise ValueError(f"No approved card content for objection {objection_id}")
        cards.append(
            ApprovedCard(
                objection_id=objection_id,
                category=str(item["category"]),
                title=str(item["playbook_objection"]),
                spoken=str(content["spoken"]),
                written=str(content["written"]),
                claims=tuple(str(claim) for claim in content["claims"]),
                discovery_question=str(content["discovery_question"]),
                next_step=str(content["next_step"]),
                keywords=tuple(str(word) for word in content["keywords"]),
                persona_keywords=tuple(str(word) for word in content["persona_keywords"]),
                context_keywords=tuple(str(word) for word in content["context_keywords"]),
                roles=tuple(str(role) for role in content["roles"]),
                sources=tuple(content["sources"]),
            )
        )
    return tuple(cards)


APPROVED_CARDS = _build_cards()
CARDS_BY_ID: dict[str, ApprovedCard] = {card.objection_id: card for card in APPROVED_CARDS}

_ORPHANED = tuple(sorted(set(CARD_CONTENT) - set(CARDS_BY_ID)))
if _ORPHANED:  # pragma: no cover - guards a content/taxonomy mismatch
    raise ValueError(f"Card content defined for unknown objection ids: {_ORPHANED}")


def source_payload(source: SourceLocator) -> dict[str, Any]:
    return {
        "reference_id": source.reference_id,
        "instrument": source.instrument,
        "locator": source.locator,
        "url": source.url,
        "verification": source.verification,
        "verification_note": source.verification_note,
        "counsel_status": source.counsel_status,
    }


def card_payload(card: ApprovedCard) -> dict[str, Any]:
    return {
        "objection_id": card.objection_id,
        "category": card.category,
        "title": card.title,
        "spoken": card.spoken,
        "written": card.written,
        "claims": list(card.claims),
        "discovery_question": card.discovery_question,
        "next_step": card.next_step,
        "keywords": list(card.keywords),
        "persona_keywords": list(card.persona_keywords),
        "context_keywords": list(card.context_keywords),
        "roles": list(card.roles),
        "sources": [source_payload(source) for source in card.sources],
        "as_of": AS_OF,
        "cards_reviewed": CARDS_REVIEWED,
        "counsel_status": card.counsel_status,
    }
