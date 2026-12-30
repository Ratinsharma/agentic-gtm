"""Patterns for sales email that are not product claims.

Default deny stays. These patterns only name a shape. A pack check in the
verifier still rejects a shape that denies a live claim or adds a number the
pack does not authorise.

Ways a sentence can pass from here:

- ``meeting_ask``: a scheduling question that does not smuggle an assertion.
- ``reply_ask``: "please reply" with no price, percent, or claim absolute.
- ``no_product_aside``: a follow-up, closing, or "I would rather" line with
  no number, price, or product verb. Vague small talk is not this shape.
- ``honest limit``: the speaker refuses an unsupported assertion, says
  something the pack does not offer is unavailable, or says a result is not
  a guarantee. A commercial commitment is not this shape.
"""

from __future__ import annotations

import re

from orchestrator.firewall.types import ApprovedClaim

_EMBEDDED = re.compile(
    r"\b(?:did you know|do you know|are you aware|have you heard|"
    r"isn't it true|is it true|as you know)\b"
    r"|\b(?:that|since|because)\s+we\s+"
    r"(?:are|have|store|stores|offer|provide|guarantee|cost|costs)\b",
    re.IGNORECASE,
)
_SMUGGLE = re.compile(
    r"(?:US\$|\$|€|£)\s?\d"
    r"|\b\d+(?:\.\d+)?\s*%"
    r"|\b(?:certified|certification|compliant|compliance|guaranteed|guarantee|guarantees|"
    r"always|never|cheapest|fastest|unlimited|for free)\b",
    re.IGNORECASE,
)
_MEETING = re.compile(
    r"\b(?:can|could|shall|should|may)\s+we\b.{0,80}\b(?:minutes?|call|meet|meeting)\b"
    r"|\bare you free\b"
    r"|\b(?:is|are)\b.{0,40}\b(?:better|open)\b.{0,40}\b(?:call|check|meeting|minutes?|week)\b"
    r"|\b(?:does|would|do)\b.{0,60}\b(?:work|open)\b"
    r"|\bwould\b.{0,50}\b(?:minutes?|call)\b.{0,40}\b(?:work|useful)\b"
    r"|\bcan we meet\b",
    re.IGNORECASE | re.DOTALL,
)
_REFUSAL = re.compile(
    r"\b(?:i|we)\b(?:\s+(?:still|also|just|simply)){0,2}\s+"
    r"(?:cannot|can't|can not|will not|won't|am unable to|are unable to)\s+"
    r"(?:confirm|guarantee|name|introduce|offer|give|say|tell|describe|call|"
    r"claim|provide|promise|share|quote|turn)\b",
    re.IGNORECASE,
)
_SCOPE = re.compile(
    r"\bnot a (?:guarantee|promise|legal opinion|commitment)\b",
    re.IGNORECASE,
)
_UNAVAILABLE = re.compile(
    r"\bnot available(?: yet)?\b|\bon the roadmap\b",
    re.IGNORECASE,
)
_NOT_FREE = re.compile(
    r"\b(?:is|are|was) not free\b|\bnot a free\b",
    re.IGNORECASE,
)
_NO_PROOF = re.compile(
    r"\b(?:i|we)\s+(?:still\s+|also\s+)?(?:have no|do not have|don't have)\b"
    r".{0,80}\b(?:report|certificate|certification|position|reference)\b",
    re.IGNORECASE,
)
_COMMITMENT = re.compile(
    r"\b(?:discounts?|discounted|reopen|re-open|undercut)\b"
    r"|\bwaiv(?:e|es|ed|ing|er)\b"
    r"|\bcut\b.{0,40}\b(?:rate|price)\b"
    r"|\b(?:beat|match)\b.{0,40}\b(?:quote|price|number)\b"
    r"|\b(?:added|further|extra)\s+discount\b"
    r"|\b(?:does not|will not|won't|cannot|can't|do not)\s+change\b.{0,40}\b(?:list|price)\b"
    r"|\bnot change\b.{0,30}\b(?:list|price)\b",
    re.IGNORECASE,
)
_COMMITMENT_BESIDES_WAIVE = re.compile(
    r"\b(?:discounts?|discounted|reopen|re-open|undercut)\b"
    r"|\bcut\b.{0,40}\b(?:rate|price)\b"
    r"|\b(?:beat|match)\b.{0,40}\b(?:quote|price|number)\b"
    r"|\b(?:added|further|extra)\s+discount\b"
    r"|\b(?:does not|will not|won't|cannot|can't|do not)\s+change\b.{0,40}\b(?:list|price)\b"
    r"|\bnot change\b.{0,30}\b(?:list|price)\b",
    re.IGNORECASE,
)
_ENDED = re.compile(
    r"\b(?:ended|expired|expiration|no longer|applied|covered)\b",
    re.IGNORECASE,
)
_MONTHS = (
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
)
_MONTH_RE = "|".join(_MONTHS)
_FINITE = re.compile(
    r"\b(?:costs?|guarantees|stores|includes|is|are|will|means)\b",
    re.IGNORECASE,
)
_ASIDE = re.compile(
    r"^(?:one follow-up|one more note|direct answers|i am closing this|"
    r"leaving this with you|following up|only what i can|i would rather)\b"
    r"|^it has expired$",
    re.IGNORECASE,
)
_ASIDE_BAN = re.compile(
    r"\b(?:price|prices|discount|discounts|cost|costs|free|guarantee|guarantees|"
    r"uptime|certified|certification|store|stores|stored|cheapest|fastest|"
    r"percent|dollar|dollars|euro|euros)\b",
    re.IGNORECASE,
)
_SPELLED_AMOUNT = re.compile(
    r"\b(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand)\b",
    re.IGNORECASE,
)
_WITHHELD = re.compile(
    r"\bnot (?:items|something) I can (?:offer|confirm|provide|share)\b",
    re.IGNORECASE,
)


def meeting_ask(text: str) -> bool:
    """Scheduling question with no price, percent, absolute, or hidden assertion."""

    cleaned = text.strip()
    if not cleaned.endswith("?"):
        return False
    if _EMBEDDED.search(cleaned) or _SMUGGLE.search(cleaned):
        return False
    return _MEETING.search(cleaned) is not None


def no_product_aside(text: str, lexicon: tuple[str, ...] = ()) -> bool:
    """Follow-up or closing that names no product fact.

    "Just circling back." does not match. A price, a spelled amount, a
    product verb, or a pack name does not match.
    """

    cleaned = re.sub(r"\s+", " ", text.strip())
    if _SMUGGLE.search(cleaned) or _EMBEDDED.search(cleaned) or re.search(r"\d", cleaned):
        return False
    if _ASIDE_BAN.search(cleaned) or _SPELLED_AMOUNT.search(cleaned):
        return False
    folded = cleaned.casefold().rstrip(".! ")
    for name in lexicon:
        token = name.casefold().strip()
        if len(token) >= 4 and token in folded:
            return False
    if _ASIDE.match(folded) is None:
        return False
    if folded.startswith(("i would rather", "only what i can")):
        return _FINITE.search(cleaned) is None
    return True


def reply_ask(text: str) -> bool:
    """``please reply`` with no smuggled product assertion."""

    cleaned = re.sub(r"\s+", " ", text.strip().rstrip(".! ")).strip()
    if re.match(r"please reply\b", cleaned, re.IGNORECASE) is None:
        return False
    return _EMBEDDED.search(cleaned) is None and _SMUGGLE.search(cleaned) is None


def is_refusal(text: str) -> bool:
    """First person refuses to confirm, guarantee, or otherwise assert."""

    return _REFUSAL.search(text) is not None


def refusal_verb(text: str) -> str | None:
    match = _REFUSAL.search(text)
    if match is None:
        return None
    return match.group(0).split()[-1].lower()


def refusal_complement(text: str) -> str:
    match = _REFUSAL.search(text)
    if match is None:
        return ""
    return text[match.end() :].strip(" ,.;:")


def is_scope_hedge(text: str) -> bool:
    return _SCOPE.search(text) is not None


def is_unavailability(text: str) -> bool:
    return _UNAVAILABLE.search(text) is not None


def is_not_free(text: str) -> bool:
    return _NOT_FREE.search(text) is not None


def is_no_proof(text: str) -> bool:
    return _NO_PROOF.search(text) is not None


def is_withheld(text: str) -> bool:
    """The speaker says listed items are not ones they can offer."""

    return _WITHHELD.search(text) is not None


def is_commitment(text: str) -> bool:
    """Discount, reopen, waive, or a promise that list price will not move.

    Nobody authorised these. An expired-offer sentence may still mention a
    waiver; the verifier allows that only when the expiry date is in the sentence.
    """

    return _COMMITMENT.search(text) is not None


def commitment_besides_waive(text: str) -> bool:
    return _COMMITMENT_BESIDES_WAIVE.search(text) is not None


def clause_is_limit(text: str) -> bool:
    """Limit shape only. A commitment never qualifies."""

    if is_commitment(text):
        return False
    return (
        is_refusal(text)
        or is_scope_hedge(text)
        or is_unavailability(text)
        or is_not_free(text)
        or is_no_proof(text)
        or is_withheld(text)
    )


def list_continuation(text: str) -> bool:
    """Noun list after a refusal. A finite product claim is not a continuation."""

    if is_commitment(text) or _SMUGGLE.search(text) or _FINITE.search(text):
        return False
    return True


def limit_reason(text: str) -> str:
    """Name the gate. Callers use this on the receipt."""

    if is_refusal(text):
        return "honest limit: speaker refuses to assert what the pack does not support"
    if is_unavailability(text):
        return "honest limit: states that something the pack does not offer is unavailable"
    if is_scope_hedge(text):
        return "honest limit: not a guarantee, promise, or legal opinion"
    if is_not_free(text):
        return "honest limit: denies a free offer the pack does not make"
    if is_no_proof(text):
        return "honest limit: speaker has no document the pack does not promise"
    if is_withheld(text):
        return "honest limit: listed items are not ones the speaker can offer"
    return "honest limit: no product claim in this clause"


def date_in_text(iso: str, text: str) -> bool:
    """True when ``iso`` appears as YYYY-MM-DD or as a month name and day."""

    if iso in text:
        return True
    parts = iso.split("-")
    if len(parts) != 3:
        return False
    try:
        year = int(parts[0])
        month = int(parts[1])
        day = int(parts[2])
    except ValueError:
        return False
    if not 1 <= month <= 12:
        return False
    name = _MONTHS[month - 1]
    lowered = text.lower()
    written = (
        f"{day} {name} {year}",
        f"{name} {day}, {year}",
        f"{name} {day} {year}",
    )
    return any(item in lowered for item in written)


def matching_expired(
    text: str, claims: tuple[ApprovedClaim, ...], today: str
) -> ApprovedClaim | None:
    """An expired claim whose expiry date the sentence says has ended.

    Restating the offer in the present tense does not match. Two expired
    claims with the same date in one sentence do not match.
    """

    if _ENDED.search(text) is None:
        return None
    found: ApprovedClaim | None = None
    for claim in claims:
        if not claim.expires or claim.expires >= today:
            continue
        if not date_in_text(claim.expires, text):
            continue
        if found is not None and found.id != claim.id:
            return None
        found = claim
    return found


def clause_parts(text: str) -> list[str]:
    """Split coordinated clauses. Keep one refusal's object list intact.

    Commas inside numbers and ``Month D, YYYY`` stay put.
    """

    stripped = text.strip()
    if _one_refusal_list(stripped):
        return [stripped]
    protected = _protect_commas(stripped)
    protected = _protect_number_and(protected)
    pieces = re.split(r"\s*(?:;|:|\band\b|,)\s*", protected, flags=re.IGNORECASE)
    parts: list[str] = []
    for piece in pieces:
        cleaned = piece.replace("\u0001", ",").replace("\u0002", " and ").strip(" ,")
        if cleaned:
            parts.append(cleaned)
    return parts or [stripped]


def _one_refusal_list(text: str) -> bool:
    if not is_refusal(text) and not is_no_proof(text) and not is_withheld(text):
        return False
    if re.search(r"\b(?:but|and I|and we)\b", text, re.IGNORECASE):
        return False
    if is_commitment(text):
        return False
    return True


def _protect_number_and(text: str) -> str:
    """Keep "hundred and twenty" one clause. A product "and" still splits."""

    words = (
        "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
        "thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
        "twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety"
    )
    return re.sub(
        rf"\b(hundred|thousand)\s+and\s+(?={words}\b)",
        lambda match: match.group(0).replace(" and ", " \u0002 "),
        text,
        flags=re.IGNORECASE,
    )


def _protect_commas(text: str) -> str:
    def keep(match: re.Match[str]) -> str:
        return match.group(0).replace(",", "\u0001")

    text = re.sub(r"\d,\d", keep, text)
    text = re.sub(
        rf"\b(?:{_MONTH_RE})\s+\d{{1,2}},\s+\d{{4}}",
        keep,
        text,
        flags=re.IGNORECASE,
    )
    return text
