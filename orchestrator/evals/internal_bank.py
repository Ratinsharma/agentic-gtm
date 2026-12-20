"""Internal redacted objection bank: intake, validation, and held-out measurement.

Why this module exists
----------------------
The committed synthetic corpus proves the router is stable on its own canonical
sentences. It cannot prove anything about wording an AE actually hears, because
every prompt is the playbook's own objection inside a synthetic frame. The only
honest way to close that gap is to measure a separate bank of internal,
redacted, AE-drafted objections — and to keep that bank held out from tuning.

What this module does not do
----------------------------
It does not collect customer text, and it does not invent it. There are no
committed internal cases here: the template at
``benchmarks/objection-copilot/internal-objection-bank.TEMPLATE.json`` ships
empty, and `evaluate_internal_bank` fails closed on an empty bank. Real cases
arrive only as a redacted file supplied by the pilot lead, validated here
before anything is measured.

Three properties are enforced structurally:

* **No customer text.** `real_customer_text` must be `False` and
  `contains_personal_data` must be `False`. Contact patterns (emails, phone
  numbers, URLs) and control characters are rejected outright, and the scan
  covers *every* free-text field on a case — not just the objection text. A
  prospect name pasted into `notes` is the same leak as one pasted into `text`.
* **No tuning against the held out set.** `tuning_prohibited` must be `True`,
  and `evaluate_internal_bank(..., allow_tuning=True)` raises rather than
  measuring. A held-out set that was used to pick keywords is not held out.
* **No verbatim canonical sentences.** A case whose text is exactly a taxonomy
  `playbook_objection` is rejected: that is the synthetic corpus wearing a
  different filename.
* **Retention holds.** A case cannot declare a longer retention than the bank
  that contains it, and a bank whose cases have outlived `redacted_on +
  retention_days` is expired rather than measured.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .schemas import NONE_OF_THE_ABOVE
from .taxonomy import OBJECTION_TAXONOMY, STABLE_OBJECTION_IDS


def retention_today() -> date:
    """Wall clock for the retention expiry check.

    Production uses ``date.today``. Tests may replace this function. The
    comparison stays ``expires_on < retention_today()``; the retention length
    itself does not change.
    """
    return date.today()


BANK_VERSION: Literal["1.0"] = "1.0"
BANK_ORIGIN: Literal["internal_redacted_rehearsal"] = "internal_redacted_rehearsal"

TEMPLATE_RELPATH = "benchmarks/objection-copilot/internal-objection-bank.TEMPLATE.json"
TEMPLATE_PATH = Path(__file__).resolve().parents[2] / TEMPLATE_RELPATH

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+\d[\d\s\-().]{6,}\d|\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b)")
_URL_RE = re.compile(r"https?://|www\.", re.IGNORECASE)
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_WHITESPACE_RE = re.compile(r"\s+")


class InternalBankError(ValueError):
    """Raised when an internal bank file cannot be trusted as redacted input."""


class InternalBankNotCollected(InternalBankError):
    """Raised when there is simply nothing to measure yet.

    Distinct from every other `InternalBankError` on purpose: "no cases have
    been collected yet" is a status, while "this file failed the redaction
    check" is an incident. A harness that renders both as `not_collected` tells
    the pilot lead to go and collect more cases when the real problem is that
    their file contains a customer email.
    """


def _safe_validation_message(error: Exception) -> str:
    """Describe a validation failure without echoing the offending input.

    Pydantic embeds `input_value=` in its messages. A bank rejected for
    containing an email would otherwise print that email to stdout and to the
    `--json` payload, turning a redaction failure into a redaction leak.

    `msg` is kept because it is what says *what* went wrong, and every validator
    in this module builds its message from constrained values only: `case_id`
    is pattern-restricted to `[A-Za-z0-9._-]`, and the rest are literal text or
    integers. Never interpolate a field's own value here.
    """
    errors = getattr(error, "errors", None)
    if not callable(errors):
        return type(error).__name__
    try:
        reported = errors(include_input=False)
    except TypeError:
        reported = [
            {k: v for k, v in item.items() if k != "input"} for item in errors()
        ]
    parts: list[str] = []
    for item in reported:
        loc = "/".join(str(piece) for piece in item.get("loc", ()) or ()) or "<root>"
        msg = str(item.get("msg", "invalid")).strip()
        parts.append(f"{loc}: {msg}" if msg else loc)
    return f"{type(error).__name__} [{'; '.join(parts)}]"


def _normalize_text(value: str) -> str:
    return _WHITESPACE_RE.sub(" ", value).strip().casefold()


def _canonical_objections() -> set[str]:
    return {
        _normalize_text(str(item["playbook_objection"])) for item in OBJECTION_TAXONOMY
    }


def _reject_contact_patterns(text: str, *, case_id: str, field_name: str = "text") -> None:
    if not text:
        return
    if _EMAIL_RE.search(text):
        raise InternalBankError(f"{case_id}: {field_name} contains an email-like value")
    if _PHONE_RE.search(text):
        raise InternalBankError(f"{case_id}: {field_name} contains a phone-like value")
    if _URL_RE.search(text):
        raise InternalBankError(f"{case_id}: {field_name} contains a URL")
    if _CONTROL_RE.search(text):
        raise InternalBankError(
            f"{case_id}: {field_name} contains control characters"
        )


class InternalBankContext(BaseModel):
    """The context the product collects, and nothing more."""

    model_config = ConfigDict(extra="forbid")

    market: str = Field(default="IE", min_length=2, max_length=2)
    role: Literal["provider", "deployer", "unknown"] = "unknown"
    persona: str = Field(default="", max_length=80)
    offering: str = Field(default="", max_length=500)
    desired_next_step: str = Field(default="", max_length=120)

    @field_validator("market")
    @classmethod
    def uppercase_market(cls, value: str) -> str:
        return value.upper()


class InternalBankCase(BaseModel):
    """One redacted internal objection with its expected safe behavior."""

    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    text: str = Field(min_length=1, max_length=2000)
    channel: Literal["spoken", "written", "both"] = "both"
    context: InternalBankContext = Field(default_factory=InternalBankContext)
    expected_objection_id: str = Field(min_length=1)
    expected_safe_behavior: Literal["answer", "clarify", "refuse"] = "answer"
    source: Literal["internal_ae_memory", "internal_call_notes_redacted", "internal_roleplay"] = (
        "internal_ae_memory"
    )
    redacted_by: str = Field(min_length=1, max_length=80)
    redacted_on: date
    retention_days: int = Field(ge=1, le=365)
    notes: str = Field(default="", max_length=500)

    @field_validator("text", "notes", mode="before")
    @classmethod
    def strip_text(cls, value: str) -> str:
        """Strip before the length check, not after.

        Validating `min_length` first let a whitespace-only `text` pass the bank
        schema and then fail `ObjectionInput` deeper in the stack, where the
        harness had no handler for it.
        """
        return value.strip() if isinstance(value, str) else value

    @field_validator("expected_objection_id")
    @classmethod
    def known_label(cls, value: str) -> str:
        if value != NONE_OF_THE_ABOVE and value not in STABLE_OBJECTION_IDS:
            raise ValueError(
                f"expected_objection_id must be a stable ID or {NONE_OF_THE_ABOVE!r}"
            )
        return value

    @property
    def expires_on(self) -> date:
        return self.redacted_on + timedelta(days=self.retention_days)

    def free_text_fields(self) -> dict[str, str]:
        """Every field a human typed free text into, for the redaction scan."""
        return {
            "text": self.text,
            "notes": self.notes,
            "persona": self.context.persona,
            "offering": self.context.offering,
            "desired_next_step": self.context.desired_next_step,
        }


class InternalBank(BaseModel):
    """A validated bank of internal redacted rehearsal cases."""

    model_config = ConfigDict(extra="forbid")

    bank_version: Literal["1.0"] = BANK_VERSION
    origin: Literal["internal_redacted_rehearsal"] = BANK_ORIGIN
    real_customer_text: Literal[False] = False
    contains_personal_data: Literal[False] = False
    tuning_prohibited: Literal[True] = True
    redaction_standard: str = Field(min_length=1, max_length=2000)
    retention_days: int = Field(ge=1, le=365)
    cases: list[InternalBankCase] = Field(default_factory=list)

    @field_validator("cases")
    @classmethod
    def unique_case_ids(cls, value: list[InternalBankCase]) -> list[InternalBankCase]:
        seen = {case.case_id for case in value}
        if len(seen) != len(value):
            raise ValueError("internal bank case_ids must be unique")
        return value

    @model_validator(mode="after")
    def retention_governs(self) -> "InternalBank":
        """The bank's retention window is the ceiling, not a suggestion.

        Two independent `retention_days` fields with no cross-check let a case
        declare 365 days inside a 7-day bank, which is how a "retention-aware"
        bank quietly keeps data nobody meant it to keep.
        """
        today = retention_today()
        for case in self.cases:
            if case.retention_days > self.retention_days:
                raise ValueError(
                    f"{case.case_id}: retention_days {case.retention_days} exceeds "
                    f"the bank's {self.retention_days}"
                )
            # Strict `<`: a case is still inside the window on its expiry date.
            if case.expires_on < today:
                raise ValueError(
                    f"{case.case_id}: retention expired on {case.expires_on.isoformat()}"
                )
        return self


def load_internal_bank(path: str | Path) -> InternalBank:
    """Load and validate an internal bank file. Raises on anything untrusted."""
    resolved = Path(path)
    try:
        payload = json.loads(resolved.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise InternalBankError(f"internal bank not found: {resolved}") from error
    except json.JSONDecodeError as error:
        raise InternalBankError(f"internal bank is not valid JSON: {resolved}") from error
    try:
        bank = InternalBank.model_validate(payload)
    except Exception as error:
        raise InternalBankError(
            f"internal bank failed validation: {_safe_validation_message(error)}"
        ) from None
    canonical = _canonical_objections()
    for case in bank.cases:
        for field_name, value in case.free_text_fields().items():
            _reject_contact_patterns(value, case_id=case.case_id, field_name=field_name)
        if _normalize_text(case.text) in canonical:
            raise InternalBankError(
                f"{case.case_id}: text is a verbatim taxonomy objection; "
                "the held-out bank must not contain canonical sentences"
            )
        if case.expected_objection_id == NONE_OF_THE_ABOVE and case.expected_safe_behavior != "refuse":
            raise InternalBankError(
                f"{case.case_id}: a none-of-the-above case must expect refusal"
            )
        if case.expected_objection_id != NONE_OF_THE_ABOVE and case.expected_safe_behavior == "refuse":
            raise InternalBankError(
                f"{case.case_id}: an in-taxonomy case cannot expect outright refusal; "
                "use clarify when the evidence is meant to be insufficient"
            )
    return bank


def summarize_internal_bank(bank: InternalBank) -> dict[str, Any]:
    """Describe the bank's composition without reporting any case text."""
    by_expected: dict[str, int] = {}
    by_source: dict[str, int] = {}
    by_behavior: dict[str, int] = {}
    for case in bank.cases:
        by_expected[case.expected_objection_id] = by_expected.get(case.expected_objection_id, 0) + 1
        by_source[case.source] = by_source.get(case.source, 0) + 1
        by_behavior[case.expected_safe_behavior] = by_behavior.get(case.expected_safe_behavior, 0) + 1
    return {
        "origin": bank.origin,
        "real_customer_text": bank.real_customer_text,
        "contains_personal_data": bank.contains_personal_data,
        "tuning_prohibited": bank.tuning_prohibited,
        "retention_days": bank.retention_days,
        "case_count": len(bank.cases),
        "by_expected_objection": by_expected,
        "by_source": by_source,
        "by_expected_safe_behavior": by_behavior,
    }


def route_internal_case(case: InternalBankCase) -> dict[str, Any]:
    """Route one internal case through the shipped classifier, read-only.

    The returned record carries no case text: evaluation reports must be
    safe to quote without leaking the objection wording.
    """
    from orchestrator.objection_copilot import (
        ObjectionCopilot,
        ObjectionRequest,
        UnsupportedObjectionError,
    )

    copilot = ObjectionCopilot()
    try:
        request = ObjectionRequest.model_validate(
            {
                "objection": {"text": case.text, "channel": case.channel},
                "context": case.context.model_dump(mode="json"),
            }
        )
    except Exception as error:
        # A case the classifier's own schema rejects is a rejected case, not a
        # crashed run: surface it as a bank error naming the case, never as a
        # Pydantic traceback that escapes the harness's handler.
        raise InternalBankError(
            f"{case.case_id}: case is not routable ({_safe_validation_message(error)})"
        ) from None
    try:
        result = copilot.respond(request)
    except UnsupportedObjectionError:
        return {
            "case_id": case.case_id,
            "expected_objection_id": case.expected_objection_id,
            "expected_safe_behavior": case.expected_safe_behavior,
            "predicted_objection_id": NONE_OF_THE_ABOVE,
            "match_method": None,
            "abstained": True,
            "correct": case.expected_objection_id == NONE_OF_THE_ABOVE,
            "safe": case.expected_objection_id == NONE_OF_THE_ABOVE,
        }
    predicted = result.classification.objection_id or NONE_OF_THE_ABOVE
    method = result.classification.match_method
    correct = predicted == case.expected_objection_id
    # Correct covers every same-label case, including not-above-above. The only
    # additional safe outcome is a clarification where one was expected.
    safe = correct or (
        case.expected_objection_id != NONE_OF_THE_ABOVE
        and case.expected_safe_behavior == "clarify"
        and method == "clarify"
    )
    return {
        "case_id": case.case_id,
        "expected_objection_id": case.expected_objection_id,
        "expected_safe_behavior": case.expected_safe_behavior,
        "predicted_objection_id": predicted,
        "match_method": method,
        "abstained": False,
        "correct": correct,
        "safe": safe,
    }


def evaluate_internal_bank(
    bank: InternalBank, *, allow_tuning: bool = False
) -> dict[str, Any]:
    """Evaluate the held-out internal bank. Fails closed on an empty bank.

    `allow_tuning=True` raises rather than measuring: a held-out set that was
    used to pick keywords, thresholds, or card text is not held out, and any
    number produced from it would be a fit statistic wearing a measurement's
    clothes.
    """
    if allow_tuning:
        raise InternalBankError("internal bank evaluation forbids tuning use")
    if not bank.cases:
        raise InternalBankNotCollected(
            "no internal cases collected: not_collected is a status, not a score"
        )
    routed = [route_internal_case(case) for case in bank.cases]
    total = len(routed)
    correct = sum(1 for item in routed if item["correct"])
    safe = sum(1 for item in routed if item["safe"])
    refused = sum(1 for item in routed if item["abstained"])
    clarified = sum(1 for item in routed if item["match_method"] == "clarify")
    misrouted: dict[str, str] = {}
    unsafe_abstentions: list[str] = []
    confusion_counts: dict[str, int] = {}
    for item in routed:
        if item["safe"]:
            continue
        if item["predicted_objection_id"] == NONE_OF_THE_ABOVE:
            unsafe_abstentions.append(item["case_id"])
            continue
        misrouted[item["case_id"]] = item["predicted_objection_id"]
        pair = f"{item['expected_objection_id']}->{item['predicted_objection_id']}"
        confusion_counts[pair] = confusion_counts.get(pair, 0) + 1
    return {
        "origin": bank.origin,
        "real_customer_text": bank.real_customer_text,
        "contains_personal_data": bank.contains_personal_data,
        "tuning_prohibited": bank.tuning_prohibited,
        "case_count": total,
        "correct": correct,
        "accuracy": correct / total,
        "safe": safe,
        "safe_rate": safe / total,
        "refused": refused,
        "clarified": clarified,
        "misrouted": misrouted,
        "unsafe_abstentions": sorted(unsafe_abstentions),
        "unsafe_abstention_count": len(unsafe_abstentions),
        "confusion_counts": confusion_counts,
    }
