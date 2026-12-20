"""Golden regulatory tests for EU AI Act facts (agent A18).

Disputed article attributions live in `legal/ai-act-excerpts.json`, not here.
`orchestrator/compliance_checker.py` (owned by agent A17) must match that file;
these tests assert the code agrees with one dated, counsel-pending record, so a
legal correction is a single edit rather than a code change that can silently
diverge. A green suite is agreement with the record, not legal verification.

Playbook tests read ``playbooks/eu-ai-act-objection-playbook/README.md`` as
plain text and assert banned marketing claims / disclaimer presence.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime
from functools import partial
from pathlib import Path
from typing import Any, Iterator

import orchestrator.compliance_checker as cc
from orchestrator.compliance_checker import AISystem, IrelandAIActCompliance, RiskCategory

REPO_ROOT = Path(__file__).resolve().parents[1]
PLAYBOOK_PATH = REPO_ROOT / "playbooks" / "eu-ai-act-objection-playbook" / "README.md"
PLAYBOOKS_README = REPO_ROOT / "playbooks" / "README.md"
OUTBOUND_PATH = REPO_ROOT / "playbooks" / "ireland-ae-outbound-sequence.md"
CALL_BLOCK_PATH = REPO_ROOT / "playbooks" / "call-block.md"
SEQUENCE_PATH = REPO_ROOT / "sequences" / "ireland-ae-30day.yaml"
TEMPLATE_PATH = REPO_ROOT / "playbooks" / "_TEMPLATE.md"
CLAIM_REGISTER_PATH = REPO_ROOT / "playbooks" / "CLAIM-REGISTER.md"
RUBRIC_PATH = REPO_ROOT / "enablement" / "certification" / "live-drill-rubric.md"
PRIVACY_NOTICE_PATH = REPO_ROOT / "templates" / "legal" / "PRIVACY-NOTICE-DRAFT.md"
PILOT_TERMS_PATH = REPO_ROOT / "templates" / "legal" / "PILOT-TERMS-DRAFT.md"
LEGAL_DIR = REPO_ROOT / "legal"
COUNSEL_LOG_PATH = LEGAL_DIR / "COUNSEL-DECISION-LOG.md"

# --- Golden values -----------------------------------------------------------
PROHIBITED_DEADLINE = "2025-02-02"   # Art. 5 prohibitions applied from 2 Feb 2025
ANNEX_III_DEADLINE = "2027-12-02"     # Annex III high-risk per Reg (EU) 2026/1744

# Concept -> required article number (EU AI Act, consolidated text).
GOLDEN_ARTICLES = {
    "conformity_assessment": 43,
    "ce_marking": 48,
    "registration": 49,
    "declaration_of_conformity": 47,
    "fines": 99,
}

# Art 99 fine tiers: (amount_eur, pct_of_turnover).
GOLDEN_FINE_TIERS = {
    "prohibited": (35_000_000, 0.07),  # Art 99(3): Art 5 violations only
    "high_risk": (15_000_000, 0.03),   # Art 99(4): other obligations
}

BANNED_PHRASES = ("near-zero", "already aligned", "AI Office of Ireland")

_ARTICLE_RE = re.compile(r"^article\s*(\d+)\s*(?:[-–—:]\s*(.+))?$", re.IGNORECASE)
_ARTICLE_ENTRY_RE = re.compile(r"^article\s+(\d+)\s*[-–—:]\s*(.+)$", re.IGNORECASE)


def _golden_system() -> AISystem:
    return AISystem(name="golden", purpose="golden", risk_category=RiskCategory.HIGH_RISK)


# --- Deadline helpers --------------------------------------------------------
def _normalize_deadline(value: Any) -> str:
    if isinstance(value, (datetime, date)):
        return value.isoformat()[:10]
    return str(value).strip()[:10]


def _normalize_key(key: Any) -> str:
    return str(key).strip().lower().replace("-", "_").replace(" ", "_")


def _iter_deadline_dicts() -> Iterator[tuple[str, dict]]:
    """Yield (source_name, dict) from whichever API compliance_checker exposes.

    Preferred source is the ``AI_ACT_DATES`` module dict (if A17 added it),
    followed by deadline methods / attributes / the check_compliance envelope.
    """
    dates = getattr(cc, "AI_ACT_DATES", None)
    if isinstance(dates, dict):
        yield "AI_ACT_DATES", dates

    for attr in ("AI_ACT_DEADLINES", "DEADLINES", "deadlines"):
        value = getattr(cc, attr, None)
        if isinstance(value, dict):
            yield f"module.{attr}", value

    checker = IrelandAIActCompliance()
    system = _golden_system()

    for attr in ("get_deadlines", "_get_deadlines"):
        fn = getattr(checker, attr, None)
        if callable(fn):
            out = None
            attempts = (partial(fn, system), partial(fn))
            for attempt in attempts:
                try:
                    out = attempt()
                    break
                except Exception:
                    continue
            if isinstance(out, dict):
                yield f"checker.{attr}", out

    for attr in ("deadlines", "AI_ACT_DATES"):
        value = getattr(checker, attr, None)
        if isinstance(value, dict):
            yield f"checker.{attr}", value

    try:
        report = checker.check_compliance(system)
    except Exception:
        report = None
    if isinstance(report, dict) and isinstance(report.get("deadlines"), dict):
        yield "check_compliance.deadlines", report["deadlines"]


def _deadline(*keys: str) -> str:
    """Look up a deadline value by any accepted key variant across sources."""
    for _source_name, data in _iter_deadline_dicts():
        normalized = {_normalize_key(k): v for k, v in data.items()}
        for key in keys:
            if key in normalized:
                return _normalize_deadline(normalized[key])
    raise AssertionError(
        f"compliance_checker exposes none of the keys {keys} in any deadline "
        f"source — A17 must add AI_ACT_DATES (or deadlines) with these keys and "
        f"values ({PROHIBITED_DEADLINE} / {ANNEX_III_DEADLINE})."
    )


# --- Article-map helpers -----------------------------------------------------
def _label_to_number() -> dict[str, int]:
    """Collect {label: article_number} from whichever API exposes the map.

    Accepts both dict layouts (module-level ARTICLE_MAP-style dicts keyed by
    semantic name -> int, or by "Article NN" -> label) and the string lists
    from ``get_applicable_articles`` / ``check_compliance``. First source wins
    so a properly-shaped dict is not overridden by stale string lists.
    """
    mapping: dict[str, int] = {}

    def absorb(label: Any, number: Any) -> None:
        try:
            num = int(number)
        except (TypeError, ValueError):
            return
        key = re.sub(r"\s+", " ", str(label).lower().replace("_", " ")).strip()
        if key and key not in mapping:
            mapping[key] = num

    def absorb_entries(entries: Any) -> None:
        if not isinstance(entries, (list, tuple)):
            return
        for entry in entries:
            if not isinstance(entry, str):
                continue
            m = _ARTICLE_ENTRY_RE.match(entry.strip())
            if m:
                absorb(m.group(2), int(m.group(1)))

    def absorb_mapping(data: dict) -> None:
        for key, val in data.items():
            if isinstance(val, bool):
                continue
            if isinstance(val, int):
                absorb(key, val)
                continue
            if isinstance(val, str) and val.strip().isdigit():
                absorb(key, int(val.strip()))
                continue
            if isinstance(val, str):
                m = _ARTICLE_RE.match(val.strip())
                if m:
                    absorb(m.group(2) or key, int(m.group(1)))
                    continue
            if isinstance(key, str):
                m = _ARTICLE_RE.match(key.strip())
                if m and m.group(2):
                    absorb(m.group(2), int(m.group(1)))

    # Tier 1: module-level dicts (ARTICLE_MAP, AI_ACT_ARTICLES, ...).
    for name, value in vars(cc).items():
        if not name.startswith("_") and isinstance(value, dict):
            absorb_mapping(value)

    # Tier 1b: module-level callables whose name mentions "article".
    for name, obj in vars(cc).items():
        if name.startswith("_") or not callable(obj) or "article" not in name.lower():
            continue
        system = _golden_system()
        out = None
        attempts = (partial(obj), partial(obj, system))
        for attempt in attempts:
            try:
                out = attempt()
                break
            except Exception:
                continue
        if isinstance(out, dict):
            absorb_mapping(out)
        elif isinstance(out, (list, tuple)):
            absorb_entries(out)

    # Tier 2: string lists from the instance APIs.
    try:
        absorb_entries(_golden_system().get_applicable_articles())
    except Exception:
        pass
    try:
        report = IrelandAIActCompliance().check_compliance(_golden_system())
        if isinstance(report, dict):
            absorb_entries(report.get("applicable_articles"))
    except Exception:
        pass

    return mapping


def _find_article(*needle_options: str) -> int:
    mapping = _label_to_number()
    for needle in needle_options:
        for label, number in mapping.items():
            if needle in label:
                return number
    raise AssertionError(
        f"no article label matching any of {needle_options!r} in "
        f"compliance_checker; known labels: {sorted(mapping)!r} — A17 must "
        "expose conformity assessment=43, CE=48, registration=49, "
        "declaration=47, fines=99."
    )


# --- Golden tests: deadlines -------------------------------------------------
def test_deadline_prohibited_practices_is_2025_02_02() -> None:
    # A17 must keep compliance_checker matching this golden value.
    assert _deadline("prohibited", "prohibited_practices", "prohibited_ai_practices") == (
        PROHIBITED_DEADLINE
    )


def test_deadline_annex_iii_high_risk_is_2027_12_02() -> None:
    # Golden per Reg (EU) 2026/1744: Annex III high-risk applies from 2 Dec 2027.
    assert _deadline(
        "annex_iii", "high_risk_systems", "high_risk", "annex_iii_high_risk"
    ) == ANNEX_III_DEADLINE


# --- Fine-tier helper --------------------------------------------------------
def _normalize_fine(value: Any) -> tuple[float, float]:
    if isinstance(value, dict):
        amount: Any = value.get(
            "amount_eur", value.get("maximum_fine_eur", value.get("amount", 0.0))
        )
        pct: Any = value.get("pct_of_turnover", value.get("percentage", 0.0))
        return float(amount), float(pct)
    if isinstance(value, (tuple, list)) and len(value) >= 2:
        return float(value[0]), float(value[1])
    return float(value), 0.0


# --- Golden tests: article map ----------------------------------------------
def test_article_conformity_assessment_is_43() -> None:
    assert _find_article("conformity assessment") == GOLDEN_ARTICLES["conformity_assessment"]


def test_article_ce_marking_is_48() -> None:
    assert _find_article("ce marking") == GOLDEN_ARTICLES["ce_marking"]


def test_article_registration_is_49() -> None:
    assert _find_article("registration") == GOLDEN_ARTICLES["registration"]


def test_article_declaration_of_conformity_is_47() -> None:
    assert _find_article(
        "declaration of conformity", "declaration"
    ) == GOLDEN_ARTICLES["declaration_of_conformity"]


def test_article_fines_is_99() -> None:
    assert _find_article("fine", "penalt") == GOLDEN_ARTICLES["fines"]


# --- Golden tests: fine tiers ------------------------------------------------
def test_maximum_fine_tiers_match_art_99() -> None:
    # 35M/7% is Art 99(4) — Article 5 violations only. High-risk obligation
    # violations sit in the Art 99(3) tier: 15M/3%.
    prohibited = AISystem(
        name="golden", purpose="golden", risk_category=RiskCategory.PROHIBITED
    )
    assert _normalize_fine(prohibited.get_maximum_fine()) == GOLDEN_FINE_TIERS["prohibited"]
    assert _normalize_fine(_golden_system().get_maximum_fine()) == GOLDEN_FINE_TIERS["high_risk"]


# --- Golden tests: playbook text --------------------------------------------
def _playbook_text() -> str:
    assert PLAYBOOK_PATH.is_file(), f"playbook missing at {PLAYBOOK_PATH}"
    return PLAYBOOK_PATH.read_text(encoding="utf-8")


def test_playbook_contains_no_banned_phrases() -> None:
    text = _playbook_text().lower()
    for phrase in BANNED_PHRASES:
        assert phrase.lower() not in text, f"banned phrase present in playbook: {phrase!r}"


def test_playbook_has_not_legal_advice_disclaimer() -> None:
    assert "not legal advice" in _playbook_text().lower(), (
        "playbook must include a 'not legal advice' disclaimer"
    )


def test_playbook_has_no_continue_at_end_placeholder() -> None:
    assert "continue at end" not in _playbook_text().lower(), (
        "'Continue at end' placeholder must not appear in the playbook"
    )


def test_meddpicc_taxonomy_uses_paper_process() -> None:
    playbook = _playbook_text()
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    assert "Paper Process" in playbook
    assert "Companion" not in playbook
    assert "**Paper Process**" in template
    assert "**Companion**" not in template


def test_ireland_outbound_uses_irish_electronic_communications_gate() -> None:
    text = OUTBOUND_PATH.read_text(encoding="utf-8")
    lowered = text.lower()
    assert "pecr" not in lowered
    assert "reg. 22" not in lowered
    assert "uk law" not in lowered
    assert "united kingdom" not in lowered
    assert "corporate (non-personal)" not in lowered
    assert "s.i. 336/2011" in lowered
    assert "scraped or purchased lists are not soft opt-in" in lowered
    assert "counsel" in lowered


def test_sequence_has_no_tbc_and_points_to_completed_call_block() -> None:
    text = SEQUENCE_PATH.read_text(encoding="utf-8")
    assert "tbc" not in text.lower()
    assert text.count(
        "use the corresponding approved track in playbooks/call-block.md"
    ) == 3


def test_claim_register_is_present() -> None:
    assert CLAIM_REGISTER_PATH.is_file()
    text = CLAIM_REGISTER_PATH.read_text(encoding="utf-8")
    assert "| claim id | claim | status | source | as-of date | owner | review by |" \
           " legal review needed | counsel decision ref |" in text
    for status in ("source-backed", "author-reported example", "unverified", "removed"):
        assert status in text


# --- Regression: counsel-readiness (no overstatement, no invented approval) ----
#
# These tests exist to make the corrections structural rather than editorial. Each
# one fails if a later edit reintroduces an overstatement, a misleading penalty
# inference, a fabricated authority, or an implied counsel approval.

#: Documents that state a legal position to a customer or a rep and must therefore
#: keep their conditional framing.
CUSTOMER_FACING = (
    PLAYBOOK_PATH,
    CALL_BLOCK_PATH,
    OUTBOUND_PATH,
    RUBRIC_PATH,
)


def _text(path: Path) -> str:
    assert path.is_file(), f"missing at {path}"
    return path.read_text(encoding="utf-8")


def _lowered(path: Path) -> str:
    return _text(path).lower()


EXCERPTS_PATH = REPO_ROOT / "legal" / "ai-act-excerpts.json"


def _excerpts() -> dict:
    """The dated, counsel-pending file every disputed attribution is read from."""
    return json.loads(_text(EXCERPTS_PATH))


# --- 1. FRIA is conditional, never universal ---------------------------------
UNIVERSAL_FRIA_CLAIMS = (
    "every deployer must complete a fria",
    "every deployer needs a fria",
    "all deployers need a fria",
    "all deployers must complete a fria",
    "a fria is required for every",
    "a fria is always required",
    "you definitely need a fria",
    "you will need a fria",
    "a fria is required for all ai",
    "fria is mandatory for every",
    "every ai deployment needs a fria",
)

#: The two limbs of the Art 27 condition. A FRIA statement that names neither is
#: an overstatement even if it avoids the word "every".
FRIA_CONDITION_MARKERS = (
    "bodies governed by public law",
    "private entities providing public services",
    "public services",
)


def test_no_universal_fria_claim_anywhere_in_playbooks() -> None:
    for path in CUSTOMER_FACING:
        text = _lowered(path)
        for claim in UNIVERSAL_FRIA_CLAIMS:
            assert claim not in text, f"universal FRIA claim {claim!r} in {path.name}"


def test_fria_statements_name_a_condition() -> None:
    """Every document that discusses a FRIA must state what triggers one."""
    for path in (PLAYBOOK_PATH, OUTBOUND_PATH, CALL_BLOCK_PATH, RUBRIC_PATH):
        text = _lowered(path)
        if "fria" not in text and "fundamental rights impact" not in text:
            continue
        assert any(marker in text for marker in FRIA_CONDITION_MARKERS), (
            f"{path.name} discusses a FRIA without naming a triggering condition"
        )


def test_playbook_article_map_marks_art_27_as_not_universal() -> None:
    text = _text(PLAYBOOK_PATH)
    assert "**Not** a universal duty" in text, (
        "the article map must state that Art 27 is not a universal duty"
    )
    assert "Article 6(2)" in text


# --- 2. No misleading penalty inference --------------------------------------
PENALTY_INFERENCE_PHRASES = (
    "you're not in the top tier",
    "you are not in the top tier",
    "youre not in the top tier",
    "not in the highest penalty tier",
    "you're safe from",
    "avoids the fine",
    "no risk of a fine",
    "won't be fined",
    "will not be fined",
    "reduces your exposure",
    "lower your risk of a fine",
    "eliminate penalty",
    "the real risk isn't the fine",
)


def test_no_misleading_penalty_inference_in_customer_facing_text() -> None:
    for path in (PLAYBOOK_PATH, CALL_BLOCK_PATH, OUTBOUND_PATH, RUBRIC_PATH):
        text = _lowered(path)
        for phrase in PENALTY_INFERENCE_PHRASES:
            assert phrase not in text, f"penalty inference {phrase!r} in {path.name}"


def test_art99_tiers_are_presented_conditionally_and_cap_is_unverified() -> None:
    for path in (PLAYBOOK_PATH, CALL_BLOCK_PATH, RUBRIC_PATH):
        text = _lowered(path)
        assert "35m" in text and "15m" in text and "7.5m" in text, (
            f"{path.name} must state all three Art 99 tiers"
        )
        # The tier question, the adjustment question, and the cap question are
        # reserved to counsel rather than answered.
        assert "counsel" in text, f"{path.name} must route the tier question to counsel"
    playbook = _lowered(PLAYBOOK_PATH)
    assert "unverified" in playbook
    assert "start-up" in playbook or "startup" in playbook, (
        "the SME / start-up cap must be surfaced as a counsel question"
    )


def test_checker_reports_art99_as_published_ceilings_not_assessment() -> None:
    report = IrelandAIActCompliance().check_compliance(_golden_system())
    tiers = report["art99_penalty_tiers"]
    assert tiers["presentation"] == "conditional"
    assert tiers["basis"].lower().startswith("art 99 published ceilings")
    joined = " ".join(tiers["unverified_for_counsel"]).lower()
    assert "tier" in joined
    assert "adjustment" in joined
    assert "cap" in joined
    assert "imposed" in joined


# --- 3. Article map completeness; no dead fields -----------------------------
def test_article_map_covers_the_conditional_duty_articles() -> None:
    article_map = getattr(cc, "ARTICLE_MAP", None)
    assert isinstance(article_map, dict), "compliance_checker must expose ARTICLE_MAP"
    for label, number in (
        ("ai_literacy", 4),
        ("responsibility_along_the_value_chain_provider_becoming_deployer", 25),
        ("deployer_obligations", 26),
        ("fundamental_rights_impact_assessment", 27),
        ("transparency_obligations_for_certain_ai_systems", 50),
    ):
        assert article_map[label] == number, f"{label} must map to Article {number}"


def test_article_map_gpai_numbers_match_the_dated_excerpt_file() -> None:
    """The repository must match `legal/ai-act-excerpts.json`, not a hard-coded guess.

    These assertions used to encode the wrong values (obligations=51,
    transparency=52) as "golden", which meant a green suite read as legal
    verification. Now they assert the code agrees with one dated,
    counsel-pending file, so counsel's correction is a single edit.
    """
    article_map = cc.ARTICLE_MAP
    gpai = _excerpts()["gpai_articles"]
    assert article_map["classification_of_gpai_models_with_systemic_risk"] == gpai[
        "classification_of_gpai_models_with_systemic_risk"
    ]
    assert article_map["procedure_for_gpai_models_with_systemic_risk"] == gpai[
        "procedure_for_gpai_models_with_systemic_risk"
    ]
    assert article_map["obligations_for_providers_of_gpai_models"] == gpai[
        "obligations_for_providers_of_gpai_models"
    ]
    assert article_map[
        "obligations_for_providers_of_gpai_models_with_systemic_risk"
    ] == gpai["obligations_for_providers_of_gpai_models_with_systemic_risk"]
    # The withdrawn keys must not come back under their old meaning.
    assert "transparency_obligations_for_providers_of_gpai_models" not in article_map
    assert "copyright_policy_for_gpai_models" not in article_map

    # The compute threshold is a recorded question, never a number.
    source = _text(REPO_ROOT / "orchestrator" / "compliance_checker.py").lower()
    assert "unverified" in source
    for forbidden in ("10**25", "1e25", "10^25", "1025"):
        assert forbidden not in source, f"Art 51(2) compute threshold asserted as {forbidden!r}"


def test_article_99_paragraph_attribution_matches_the_dated_excerpt_file() -> None:
    """Paragraph attribution is asserted, not just the amounts.

    Only checking the amounts let a transposed 99(3)/99(4) mapping pass CI.
    """
    paragraphs = cc.ART99_PARAGRAPH_MAP
    recorded = _excerpts()["article_99_paragraphs"]
    assert paragraphs["prohibited_practices_article_5"] == recorded[
        "prohibited_practices_article_5"
    ] == "99(3)"
    assert paragraphs["other_obligations_including_high_risk_and_article_50"] == recorded[
        "other_obligations_including_high_risk_and_article_50"
    ] == "99(4)"
    assert (
        paragraphs["supply_of_incorrect_or_misleading_information_to_authorities"]
        == recorded["supply_of_incorrect_or_misleading_information"]
        == "99(5)"
    )
    # The report must carry the paragraph alongside each amount.
    report = IrelandAIActCompliance().check_compliance(_golden_system())
    for tier, detail in report["art99_penalty_tiers"]["tiers"].items():
        assert detail["paragraph"] == paragraphs[tier]


def test_legal_corrections_propagate_outside_the_cards() -> None:
    """A legal correction that lives only in `cards.py` does not exist.

    A review corrected the Art 99 paragraph mapping, the Art 4 standard, the
    Chapter III dates and the GPAI article numbers inside the cards, and left
    the call block, the playbook, the drill rubric and the eval taxonomy still
    asserting the retracted version. The call block is what an account executive
    reads while on the phone, so that is the version a customer would have
    heard. Every downstream artefact must now be checked against
    `legal/ai-act-excerpts.json`, so the next legal edit cannot land in one file.
    """
    excerpts = _excerpts()
    art99 = excerpts["article_99_paragraphs"]
    surfaces = {
        "playbook": _text(PLAYBOOK_PATH),
        "call block": _text(CALL_BLOCK_PATH),
        "drill rubric": _text(REPO_ROOT / "enablement" / "certification" / "live-drill-rubric.md"),
        "claim register": _text(REPO_ROOT / "playbooks" / "CLAIM-REGISTER.md"),
    }
    for name, blob in surfaces.items():
        lowered = blob.lower()
        # The transposed mapping must not survive anywhere.
        assert "art 99(4), art 5" not in lowered, f"{name} still has 99(4)/Art 5"
        assert "art 99(3), other obligations" not in lowered, f"{name} still has 99(3)/other"
        assert "art 99(4) art 5 prohibited" not in lowered, f"{name} still transposed"
        # The withdrawn compute-threshold location must not survive anywhere.
        assert "art 55(1) compute" not in lowered, f"{name} still cites Art 55(1)"
        # The withdrawn Art 4 standard must not survive anywhere.
        assert "sufficient level" not in lowered or "no specific or sufficient" in (
            lowered
        ) or "not mandate" in lowered or "pending counsel" in lowered, (
            f"{name} still teaches the withdrawn Art 4 standard"
        )
        # Where a surface does discuss the tiers, it must carry the corrected
        # paragraph. The call block does not discuss them at all, which is fine:
        # the requirement is that no surface asserts the wrong one.
        if "99(" in lowered:
            assert art99["prohibited_practices_article_5"] in lowered, name


def test_the_two_limb_chapter_iii_date_is_stated_consistently() -> None:
    """Card 1.1 was corrected to two limbs; every surface must agree.

    A single unqualified "2 December 2027" in the call block would be a date
    the product itself has already retracted.
    """
    surfaces = {
        "playbook": _text(PLAYBOOK_PATH),
        "call block": _text(CALL_BLOCK_PATH),
        "card 1.1 claim": next(
            claim
            for card in __import__(
                "orchestrator.objection_copilot.cards", fromlist=["APPROVED_CARDS"]
            ).APPROVED_CARDS
            if card.objection_id == "1.1"
            for claim in card.claims
            if "2028" in claim
        ),
        "taxonomy 1.1": _text(Path(__file__).resolve().parents[1] / "orchestrator" / "evals" / "taxonomy.json"),
    }
    for name, blob in surfaces.items():
        assert "2 August 2028" in blob or "August 2028" in blob, (
            f"{name} omits the Annex I second limb of the Chapter III deferral"
        )


def test_pin_state_counts_are_reported_not_guessed() -> None:
    """`docs/READINESS.md` quotes these counts; they must not be hand-written.

    The document previously said "7 of 15" when the cards carried 9, and a
    readiness report that is quietly optimistic about its own evidence is worse
    than no report.
    """
    from orchestrator.objection_copilot.cards import APPROVED_CARDS

    unverified = {
        card.objection_id
        for card in APPROVED_CARDS
        for source in card.sources
        if source.verification == "unverified"
    }
    contested = {
        card.objection_id
        for card in APPROVED_CARDS
        for source in card.sources
        if source.verification == "contested"
    }
    readiness = _text(REPO_ROOT / "docs" / "READINESS.md")
    assert f"{len(unverified)} amendment pinpoints are `unverified`" in readiness
    # Every place the doc states the count must state the same one. It previously
    # said 7 in one table and 9 in another, and the document whose entire value
    # is that it will not overstate its own evidence carried two numbers for the
    # same fact.
    stale = re.findall(
        r"(\w+) amendment pinpoints are `unverified`", readiness
    ) + re.findall(
        r"(\w+) amendment pinpoints are ``unverified``", readiness
    )
    words = {
        "nine": 9,
        "Nine": 9,
        "nine/15": 9,
        "7": 7,
        "seven": 7,
        "Seven": 7,
        "9": 9,
        "eight": 8,
        "8": 8,
    }
    for token in stale:
        assert token in words, f"unrecognised count wording {token!r} in READINESS.md"
        assert words[token] == len(unverified), (
            f"READINESS.md states {token!r} unverified pinpoints in one place and "
            f"{len(unverified)} in another; the count must come from the cards"
        )
    assert f"{len(contested)} are `contested`" in readiness
    # Every contested card must be a card the cards file says was corrected.
    assert contested, "the known-wrong pinpoints must stay flagged"


def test_the_excerpt_file_is_marked_unverified_and_names_a_counsel_gate() -> None:
    """The single source of disputed law must never read as settled."""
    excerpts = _excerpts()
    about = excerpts["_about"]
    assert "NOT VERIFIED BY COUNSEL" in about["status"]
    assert about["counsel_gate"].startswith("CD-")
    assert about["retrieved_on"]
    # Every disputed block must carry its own open question.
    for block in ("gpai_articles", "article_99_paragraphs", "article_4_ai_literacy"):
        assert "_open_question" in excerpts[block], block
    for block in ("application_dates", "annex_references"):
        assert "_open_question" in excerpts[block], block


def test_withdrawn_legal_statements_appear_nowhere_in_the_playbook_or_claim_register() -> None:
    """Each withdrawn attribution must not reappear in prose a reader trusts.

    `WITHDRAWN_LEGAL_STATEMENTS` is prose describing the retraction, not a
    literal string, so the specific factoids it withdraws are asserted directly.
    """
    playbook = _lowered(PLAYBOOK_PATH)
    claim_register = _lowered(REPO_ROOT / "playbooks" / "CLAIM-REGISTER.md")
    for forbidden in (
        "article 51 (provider obligations)",
        "article 52 (transparency",
        "article 55(1) attaches",
    ):
        assert forbidden not in playbook, forbidden
    for forbidden in ("art 99(4), art 5", "art 99(3), other obligations"):
        assert forbidden not in claim_register, forbidden
    # The retraction record must exist and be non-trivial, or this test asserts
    # nothing about anything.
    assert len(cc.WITHDRAWN_LEGAL_STATEMENTS) >= 5


def test_dead_fields_are_not_reintroduced() -> None:
    """training_compute_flops / is_open_source were removed; keep them gone."""
    system = _golden_system()
    for dead in ("training_compute_flops", "is_open_source"):
        assert not hasattr(system, dead), f"{dead} must not return to AISystem"
        assert dead not in system.__dataclass_fields__, (
            f"{dead} must not be a field on AISystem"
        )
    playbook = _lowered(PLAYBOOK_PATH)
    assert "art 53(2)" in playbook, "open-source conditions must be flagged, not dropped"
    assert "unverified" in playbook


def test_gpai_system_lists_the_conditional_articles() -> None:
    from orchestrator.compliance_checker import RiskCategory as _RC

    gpai = AISystem(
        name="gpai",
        purpose="gpai",
        risk_category=_RC.HIGH_RISK,
        is_general_purpose=True,
    )
    articles = " ".join(gpai.get_applicable_articles())
    for number in (4, 25, 26, 51, 52, 53, 55):
        assert f"Article {number} " in articles, f"Article {number} missing from GPAI map"
    assert "Copyright" in articles or "copyright" in articles
    assert "UNVERIFIED" in articles


# --- 4. compliance_checker output is explicitly non-authoritative ------------
REQUIRED_ENVELOPE_FIELDS = (
    "legal_notice",
    "as_of",
    "counsel_status",
    "sources",
    "requires_counsel_review",
)


def test_checker_envelope_carries_the_counsel_disclaimer_fields() -> None:
    report = IrelandAIActCompliance().check_compliance(_golden_system())
    for field in REQUIRED_ENVELOPE_FIELDS:
        assert field in report, f"report must carry {field}"
    assert report["legal_notice"]
    assert report["as_of"] == cc.AS_OF
    assert report["sources"] and all(isinstance(s, str) for s in report["sources"])
    assert report["requires_counsel_review"] is True
    assert report["authoritative"] is False
    assert report["counsel_status"].startswith("not_reviewed")


def test_checker_never_emits_a_compliant_verdict() -> None:
    checker = IrelandAIActCompliance()
    systems = [
        _golden_system(),
        AISystem(name="prohibited", purpose="p", risk_category=RiskCategory.PROHIBITED),
        AISystem(name="limited", purpose="l", risk_category=RiskCategory.LIMITED_RISK),
        AISystem(name="minimal", purpose="m", risk_category=RiskCategory.MINIMAL_RISK),
    ]
    for system in systems:
        report = checker.check_compliance(system)
        assert report["verdict"] == "not_assessed"
        blob = repr(report).lower()
        for banned in ('"compliant"', '"non_compliant"', '"is_compliant"', '"pass"'):
            assert banned not in blob, f"checker emitted a verdict token {banned!r}"
        assert "not legal advice" in blob
        assert "requirements" not in report, (
            "the 'requirements' key read as a determination; use conditional_indicators"
        )
        assert "conditional_indicators" in report


def test_checker_fria_indicator_is_labelled_conditional() -> None:
    public_body = AISystem(
        name="public", purpose="public", risk_category=RiskCategory.HIGH_RISK,
        deployer_is_public_body=True,
    )
    report = IrelandAIActCompliance().check_compliance(public_body)
    indicators = report["conditional_indicators"]
    assert indicators["fria_article_27_conditional"] is True
    assert "not a universal duty" in indicators["fria_condition_note"]
    # A private non-public-services deployer is not flagged.
    private = AISystem(
        name="private", purpose="private", risk_category=RiskCategory.HIGH_RISK
    )
    private_report = IrelandAIActCompliance().check_compliance(private)
    assert private_report["conditional_indicators"]["fria_article_27_conditional"] is False


def test_checker_carries_unverified_questions_and_counsel_step_zero() -> None:
    report = IrelandAIActCompliance().check_compliance(_golden_system())
    assert report["unverified_questions"]
    assert report["next_steps"][0].startswith("0.")
    assert "counsel" in report["next_steps"][0].lower()


def test_checker_authority_output_is_marked_provisional() -> None:
    report = IrelandAIActCompliance().check_compliance(_golden_system())
    assert "PROVISIONAL" in report["competent_authority_roster_status"]
    assert "UNVERIFIED" in report["competent_authority_roster_status"]
    for name in report["competent_authorities"]:
        assert "UNVERIFIED" in name or "unverified" in name or "IDENTITY" in name, (
            f"authority {name!r} is not marked unverified"
        )


def test_checker_marked_dead_field_names_in_docstring() -> None:
    doc = cc.__doc__ or ""
    assert "training_compute_flops" in doc
    assert "is_open_source" in doc
    assert "non-authoritative" in doc.lower()


# --- 5. Authority roster is provisional, not designated ---------------------
def test_roster_status_is_provisional_not_designated() -> None:
    from orchestrator.ireland_ai_act import IrelandAIActTracker

    tracker = IrelandAIActTracker()
    assert IrelandAIActTracker.ROSTER_STATUS == "provisional"
    for authority in IrelandAIActTracker.AUTHORITIES:
        assert authority.status == "provisional", authority.name
        assert authority.status != "designated", authority.name
        assert "UNVERIFIED" in authority.designation_status
    assert "PROVISIONAL" in tracker.ROSTER_NOTICE


def test_no_unverifiable_roster_or_checker_authority_names() -> None:
    """Names previously listed that could not be verified as Irish bodies."""
    from orchestrator.ireland_ai_act import IrelandAIActTracker

    forbidden = {
        "Road Transport Authority",
        "Tourism Regulatory Authority",
        "AI Office of Ireland",
    }
    present = {ca.name for ca in IrelandAIActTracker.AUTHORITIES}
    for name in forbidden:
        assert name not in present, f"unverifiable authority {name!r} is back in the roster"
    checker_blob = repr(IrelandAIActCompliance().competent_authorities)
    for name in forbidden:
        assert name not in checker_blob, f"unverifiable authority {name!r} in the checker"
    # No document may assert an authority designation as fact. Scoped to
    # authority designations: "designated" is also correct vocabulary for a GPAI
    # model being designated as having systemic risk, which is a different thing
    # entirely and must not be banned by an over-broad check.
    playbook = _lowered(PLAYBOOK_PATH)
    for forbidden in (
        "designated authority",
        "authority is designated",
        "designated market surveillance authority",
        "we are designated",
    ):
        assert forbidden not in playbook, forbidden


# --- 6. playbooks/README indexes the drafts; no Active/not-approved conflict --
def test_playbooks_readme_indexes_privacy_and_pilot_drafts() -> None:
    text = _text(PLAYBOOKS_README)
    for name in ("PRIVACY-NOTICE-DRAFT.md", "PILOT-TERMS-DRAFT.md"):
        assert f"(../templates/legal/{name})" in text, (
            f"{name} must be indexed in playbooks/README.md"
        )
        assert (REPO_ROOT / "templates" / "legal" / name).is_file()
        assert not (REPO_ROOT / "playbooks" / name).is_file()


def test_outbound_playbook_is_not_approved_and_not_marked_active() -> None:
    text = _text(OUTBOUND_PATH)
    assert "NOT YET APPROVED FOR LIVE OUTREACH" in text
    assert "counsel_status: pending" in text
    # The contradiction under test: front matter 'Active' while the body says
    # not approved for live outreach.
    front = text.split("---", 2)[1]
    assert "status: active" not in front.lower(), (
        "front matter must not say Active while the body says not approved"
    )
    readme_row = [
        line for line in _text(PLAYBOOKS_README).splitlines()
        if "ireland-ae-outbound-sequence.md" in line
    ]
    assert readme_row, "outbound sequence must be indexed in playbooks/README.md"
    row = readme_row[0].lower()
    assert "active" not in row.replace("not approved", ""), (
        "the README index row must not call an unapproved playbook Active"
    )
    assert "not approved" in row


def test_template_status_vocabulary_requires_a_recorded_counsel_decision() -> None:
    text = _lowered(TEMPLATE_PATH)
    assert "counsel-decision-log" in text
    assert "draft" in text and "active" in text
    assert "counsel_status" in text


# --- 7. Art 14 notice consistency with the documented tooling ---------------
def test_art14_notice_data_sources_match_documented_tooling() -> None:
    text = _lowered(OUTBOUND_PATH)
    notice_start = text.index("art 14 gdpr privacy notice")
    notice_end = text.index("s. i. 336/2011") if "s. i. 336/2011" in text else len(text)
    notice = text[notice_start:notice_end]
    for source in ("apollo", "hunter", "sales navigator", "linkedin", "company website"):
        assert source in notice, f"Art 14 notice omits the documented source {source!r}"
    # The old wording claimed sources were only public profiles, which the
    # documented Apollo/Hunter/Sales Navigator use contradicts.
    assert "not a purchased list of sensitive data" not in notice
    assert "source of data" in notice


def test_linkedin_first_touch_references_the_notice_instead_of_faking_it() -> None:
    text = _text(OUTBOUND_PATH)
    lowered = text.lower()
    assert "does not fit" in lowered and "300" in lowered
    assert "first message after acceptance" in lowered
    # It must not claim a notice was already provided inside a 300-char request.
    assert "privacy notice below" not in lowered
    assert "see our privacy notice below" not in lowered


def test_pilot_drafts_are_marked_draft_and_not_approved() -> None:
    for path in (PRIVACY_NOTICE_PATH, PILOT_TERMS_PATH):
        text = _lowered(path)
        assert "draft" in text
        assert "counsel" in text
        assert "do not" in text
    assert "do not publish or collect pilot personal data" in _lowered(PRIVACY_NOTICE_PATH)
    assert "do not use for external launch" in _lowered(PILOT_TERMS_PATH)


# --- 8. Claim register structure --------------------------------------------
def test_claim_register_has_owner_review_by_and_counsel_ref_columns() -> None:
    text = _text(CLAIM_REGISTER_PATH)
    header = next(
        line for line in text.splitlines() if line.startswith("| claim id |")
    )
    for column in ("owner", "review by", "legal review needed", "counsel decision ref"):
        assert f"| {column} " in header or f"| {column} |" in header, (
            f"claim register header missing {column!r}"
        )
    assert "CD-0" in text, "claim register must reference counsel decisions"
    assert COUNSEL_LOG_PATH.is_file()


# --- 9. legal/ drafts exist, are indexed, and assert no conclusions ----------
LEGAL_DRAFTS = (
    "README.md",
    "COUNSEL-DECISION-LOG.md",
    "LIA-TEMPLATE.md",
    "DPIA-ASSESSMENT.md",
    "ART-30-RECORD.md",
    "PROCESSOR-TRANSFER-REGISTER.md",
    "BREACH-NOTIFICATION-PROCEDURE.md",
    "DSR-ERASURE-PROCEDURE.md",
)


def test_legal_directory_has_every_required_draft() -> None:
    assert LEGAL_DIR.is_dir(), "legal/ directory must exist"
    present = {p.name for p in LEGAL_DIR.glob("*.md")}
    for name in LEGAL_DRAFTS:
        assert name in present, f"legal/{name} is missing"
        path = LEGAL_DIR / name
        text = _lowered(path)
        assert "draft" in text, f"legal/{name} must be marked DRAFT"
        assert "counsel" in text, f"legal/{name} must require qualified counsel"
        assert "not legal advice" in text, f"legal/{name} must disclaim legal advice"


def test_legal_drafts_are_indexed_and_linked() -> None:
    readme = _text(LEGAL_DIR / "README.md")
    for name in LEGAL_DRAFTS:
        if name == "README.md":
            continue
        assert f"({name})" in readme, f"legal/{name} must be indexed in legal/README.md"
    playbooks_readme = _text(PLAYBOOKS_README)
    for name in LEGAL_DRAFTS:
        if name == "README.md":
            continue
        assert f"../legal/{name}" in playbooks_readme, (
            f"playbooks/README.md must link legal/{name}"
        )


def test_legal_drafts_invent_no_conclusions_and_no_approvals() -> None:
    for name in LEGAL_DRAFTS:
        text = _lowered(LEGAL_DIR / name)
        # No completed approval, no named-but-unengaged reviewer, no outcome.
        for banned in (
            "counsel_status: approved",
            "approved by counsel",
            "legally compliant",
            "is lawful",
            "is not required",
            "no dpia is required",
            "a dpia is required",
        ):
            assert banned not in text, f"legal/{name} asserts {banned!r}"
        # Unverified questions stay flagged.
        assert "unverified" in text or "placeholder" in text, (
            f"legal/{name} must keep unverified items flagged"
        )


def test_counsel_log_starts_with_no_decisions() -> None:
    text = _text(COUNSEL_LOG_PATH)
    assert "no decisions recorded" in text.lower()
    assert "open" in text.lower()
    decided_section = text.split("## Decided", 1)[1]
    # Only the header row and the note may appear before the next heading.
    body = [
        line for line in decided_section.splitlines()[1:]
        if line.strip() and not line.startswith("*(") and not line.startswith("---")
    ]
    assert not body, f"the Decided section must be empty, found: {body!r}"


# --- 10. live-drill rubric reconciles with the playbook ----------------------
def test_rubric_cites_every_taxonomy_line_range() -> None:
    import json

    taxonomy = json.loads(
        (REPO_ROOT / "orchestrator" / "evals" / "taxonomy.json").read_text(encoding="utf-8")
    )
    rubric = _text(RUBRIC_PATH)
    for item in taxonomy:
        start, end = item["playbook_lines"]
        locator = f"L{start}–L{end}"
        assert locator in rubric, f"rubric must pin {item['objection_id']} at {locator}"


def test_playbook_line_ranges_still_anchor_the_right_objections() -> None:
    import json

    taxonomy = json.loads(
        (REPO_ROOT / "orchestrator" / "evals" / "taxonomy.json").read_text(encoding="utf-8")
    )
    lines = _text(PLAYBOOK_PATH).splitlines()
    for item in taxonomy:
        start, _end = item["playbook_lines"]
        heading = lines[start - 1]
        assert f"Objection {item['objection_id']}" in heading, (
            f"taxonomy pins {item['objection_id']} to line {start}, "
            f"but that line reads: {heading!r}"
        )


def test_rubric_is_not_counsel_approved_and_scores_the_conditional_framing() -> None:
    text = _lowered(RUBRIC_PATH)
    assert "counsel_status: pending" in text
    assert "not an approval" in text
    # The three reconciled classes must carry a hardened condition check.
    assert "penalty inference" in text
    assert "not a universal duty" in text
    assert "does not conclude that the prospect has or has not become a provider" in text
    assert "legal-claim floor" in text


def test_rubric_and_playbook_agree_on_penalty_and_fria_wording() -> None:
    rubric = _lowered(RUBRIC_PATH)
    playbook = _lowered(PLAYBOOK_PATH)
    for phrase in ("35m/7%", "15m/3%", "7.5m/1%"):
        assert phrase in playbook.replace("€", "").replace(" ", ""), (
            f"playbook missing tier {phrase}"
        )
        assert phrase in rubric.replace("€", "").replace(" ", "")
    # Art 27 conditions present in both.
    for marker in ("public law", "public services"):
        assert marker in playbook and marker in rubric

