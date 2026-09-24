"""Golden regulatory tests for EU AI Act facts (agent A18).

Golden truth values live here. ``orchestrator/compliance_checker.py`` (owned by
agent A17) must match them — if a value test fails, A17's current values are
wrong and need to be brought in line with these assertions (see EUR-Lex and
Reg (EU) 2026/1744).

Playbook tests read ``playbooks/eu-ai-act-objection-playbook/README.md`` as
plain text and assert banned marketing claims / disclaimer presence.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from functools import partial
from pathlib import Path
from typing import Any, Iterator

import orchestrator.compliance_checker as cc
from orchestrator.compliance_checker import AISystem, IrelandAIActCompliance, RiskCategory

REPO_ROOT = Path(__file__).resolve().parents[1]
PLAYBOOK_PATH = REPO_ROOT / "playbooks" / "eu-ai-act-objection-playbook" / "README.md"
OUTBOUND_PATH = REPO_ROOT / "playbooks" / "ireland-ae-outbound-sequence.md"
SEQUENCE_PATH = REPO_ROOT / "sequences" / "ireland-ae-30day.yaml"
TEMPLATE_PATH = REPO_ROOT / "playbooks" / "_TEMPLATE.md"
CLAIM_REGISTER_PATH = REPO_ROOT / "playbooks" / "CLAIM-REGISTER.md"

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
    "prohibited": (35_000_000, 0.07),  # Art 99(4): Art 5 violations only
    "high_risk": (15_000_000, 0.03),   # Art 99(3): other obligations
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
        amount = value.get("amount_eur", value.get("maximum_fine_eur", value.get("amount", 0.0)))
        pct = value.get("pct_of_turnover", value.get("percentage", 0.0))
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
    assert "| claim | status | source | as-of date | legal review needed |" in text
    for status in ("source-backed", "author-reported example", "unverified", "removed"):
        assert status in text
