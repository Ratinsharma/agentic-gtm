"""Split a draft into sentences and pull risk tokens out of each claim.

Default deny: a sentence is a claim unless it is a greeting, a sign-off, a
plain question, a scheduling question, a reply ask, a follow-up aside, or
email chrome (a subject line, a P.S., a named sign-off, a job title).
A question or a call to action that carries an assertion is a claim.
Hedges are claims.
"""

from __future__ import annotations

import re
import unicodedata

from orchestrator.firewall.sales import email_chrome, meeting_ask, no_product_aside, reply_ask
from orchestrator.firewall.types import RiskToken, Sentence, SentenceKind
from orchestrator.firewall.values import parse_iso_date, parse_month_date

_ABSOLUTE_LEMMA = {
    "guarantee": "guaranteed",
    "guarantees": "guaranteed",
    "guaranteed": "guaranteed",
    "#1": "#1",
    "number one": "#1",
    "no. 1": "#1",
    "no.1": "#1",
    "all": "universal",
    "every": "universal",
    "unlimited": "unlimited",
    "leader": "leader",
    "leaders": "leader",
    "free": "free",
    "none": "none",
}

_ABSOLUTE_RE = re.compile(
    r"#1|number one|no\.\s*1|"
    r"\b(?:best|only|first|guaranteed|guarantees|guarantee|always|never|"
    r"certified|compliant|approved|fastest|cheapest|unlimited|leader|leaders|"
    r"all|every|none|free)\b",
    re.IGNORECASE,
)

_CURRENCY_RE = re.compile(
    r"(?:US\$|\$|€|£)\s?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
    r"(?:\s+per\s+[A-Za-z]+){0,3}"
    r"|\b(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?\s+(?:USD|EUR|GBP)\b",
    re.IGNORECASE,
)
_PERCENT_RE = re.compile(r"\d+(?:\.\d+)?\s*%")
_ISO_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
_MONTH_NAMES = (
    "January|February|March|April|May|June|July|August|"
    "September|October|November|December"
)
_MONTH_DATE_RE = re.compile(
    rf"\d{{1,2}}\s+(?:{_MONTH_NAMES})\s+\d{{4}}",
    re.IGNORECASE,
)
_MONTH_FIRST_RE = re.compile(
    rf"(?:{_MONTH_NAMES})\s+\d{{1,2}},?\s+\d{{4}}",
    re.IGNORECASE,
)
_DURATION_RE = re.compile(
    r"\d+(?:\.\d+)?\s+(?:business\s+)?(?:days?|hours?|minutes?|weeks?|months?|years?)",
    re.IGNORECASE,
)
_YEAR_RE = re.compile(r"(?:19|20)\d{2}\b")
_NUMBER_RE = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")
_ENTITY_RE = re.compile(
    r"\b[A-Z][A-Za-z0-9]+(?:\s+(?:of|and|&)\s+[A-Z][A-Za-z0-9]+|\s+[A-Z][A-Za-z0-9]+)+\b"
)
_COMPANY_RE = re.compile(
    r"\b[A-Z][A-Za-z0-9&]+(?:\s+[A-Z][A-Za-z0-9&]+)*\s+"
    r"(?:Inc|Ltd|LLC|GmbH|PLC|Corp)\.?\b"
)
_ABBREV_RE = re.compile(
    r"(?:Mr|Mrs|Ms|Dr|Prof|Inc|Ltd|e\.g|i\.e|U\.S|P\.S|PS)\.",
    re.IGNORECASE,
)

_QUESTION_END = "?"
_SIGN_OFF_RE = re.compile(
    r"(?:thanks|thank you|many thanks|best|best regards|kind regards|"
    r"warm regards|regards|cheers|sincerely|talk soon|speak soon|thanks again)",
    re.IGNORECASE,
)
# Closed courtesy forms. A call to action that adds an assertion is a claim,
# so a prefix is not enough: the whole sentence has to be one of these.
_SAFE_CTA = frozenset(
    {
        "let me know",
        "let me know a time",
        "let me know a time that works",
        "please let me know",
        "please let me know a time that works",
        "please tell me if you want no further notes",
        "please tell me if you want no further contact",
        "feel free to reply",
        "happy to jump on a call",
        "would you be open to a call",
        "would you be open to a short call",
        "would you be open to a short call next week",
        "can you share a time",
        "could you share a time",
        "book a time",
        "book a call",
        "schedule a call",
        "schedule a time",
        "grab a time",
        "looking forward to hearing from you",
        "just reply",
        "just reply with a time",
    }
)
_GREETING_FULL_RE = re.compile(
    r"^(?:hi|hello|hey|dear|good morning|good afternoon|good evening)"
    r"(?:\s+[a-z][a-z'-]*)?\s*,?$",
    re.IGNORECASE,
)
_LEADING_THANKS_RE = re.compile(r"^(?:thanks|thank you|many thanks)\b", re.IGNORECASE)
_BIDI_RE = re.compile("[\u202a-\u202e\u2066-\u2069]")
_INVISIBLE_RE = re.compile("[\u200b-\u200f\u2060\ufeff]")


def prepare_surface(text: str) -> tuple[str, bool]:
    """NFKC plus stripped invisibles. Bidi controls mark the sentence unsafe."""

    unsafe = _BIDI_RE.search(text) is not None
    cleaned = unicodedata.normalize("NFKC", text)
    cleaned = _INVISIBLE_RE.sub("", cleaned)
    return cleaned, unsafe


def extract_draft(text: str, lexicon: tuple[str, ...] = ()) -> tuple[Sentence, ...]:
    """Split ``text`` and classify each sentence. Lexicon phrases become entities."""

    if not isinstance(text, str):
        raise TypeError("draft must be a string")
    sentences: list[Sentence] = []
    for start, end in _sentence_spans(text):
        raw = text[start:end]
        stripped = raw.strip()
        if not stripped:
            continue
        kind, reason, tokens, unsafe = _classify(stripped, lexicon)
        cleaned, _ = prepare_surface(stripped)
        sentences.append(
            Sentence(
                text=cleaned,
                start=start,
                end=end,
                kind=kind,
                non_claim_reason=reason,
                risk_tokens=tokens,
                unsafe_controls=unsafe,
            )
        )
    return tuple(sentences)


def extract_risk_tokens(text: str, lexicon: tuple[str, ...] = ()) -> tuple[RiskToken, ...]:
    numeric = _scan_numeric(text)
    occupied = [(token.start, token.end) for token in numeric]
    absolutes = _scan_absolutes(text, occupied)
    occupied.extend((token.start, token.end) for token in absolutes)
    entities = _scan_entities(text, lexicon, occupied)
    tokens = [*numeric, *absolutes, *entities]
    tokens.sort(key=lambda token: (token.start, token.end))
    return tuple(tokens)


def _classify(
    sentence: str, lexicon: tuple[str, ...]
) -> tuple[SentenceKind, str | None, tuple[RiskToken, ...], bool]:
    cleaned, unsafe = prepare_surface(sentence)
    tokens = extract_risk_tokens(cleaned, lexicon)
    has_hard = any(token.kind != "entity" for token in tokens)
    has_entity = any(token.kind == "entity" for token in tokens)

    if cleaned.rstrip().endswith(_QUESTION_END):
        # A meeting question can name a duration and still assert nothing.
        # An assertion hidden in the question stays a claim.
        if meeting_ask(cleaned):
            return SentenceKind.NON_CLAIM, "meeting_ask", (), unsafe
        if not has_hard and not has_entity:
            return SentenceKind.NON_CLAIM, "plain_question", (), unsafe
        return SentenceKind.CLAIM, None, tokens, unsafe

    normalised = re.sub(r"\s+", " ", cleaned.strip().rstrip(".! ")).strip()
    if _SIGN_OFF_RE.fullmatch(normalised):
        return SentenceKind.NON_CLAIM, "sign_off", (), unsafe

    if not has_hard and _GREETING_FULL_RE.fullmatch(normalised) is not None:
        return SentenceKind.NON_CLAIM, "greeting", (), unsafe

    if not has_hard and _LEADING_THANKS_RE.fullmatch(normalised):
        return SentenceKind.NON_CLAIM, "sign_off", (), unsafe

    if not has_hard and normalised.casefold() in _SAFE_CTA:
        return SentenceKind.NON_CLAIM, "call_to_action", (), unsafe
    if reply_ask(cleaned):
        return SentenceKind.NON_CLAIM, "reply_ask", (), unsafe
    if no_product_aside(cleaned, lexicon):
        return SentenceKind.NON_CLAIM, "no_product_aside", (), unsafe
    chrome = email_chrome(cleaned, lexicon)
    # "Best" is an absolute, so a named sign-off still carries a hard token.
    # A subject or a P.S. that carries one stays a claim.
    if chrome is not None and (not has_hard or chrome in {"sign_off", "signature"}):
        return SentenceKind.NON_CLAIM, chrome, (), unsafe

    return SentenceKind.CLAIM, None, tokens, unsafe


def _sentence_spans(text: str) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    start = 0
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        if char == "\n":
            _append_span(text, spans, start, index)
            start = index + 1
            index += 1
            continue
        if char in ".!?":
            if char == "." and _is_decimal_dot(text, index):
                index += 1
                continue
            if char == "." and _is_abbreviation(text, index):
                index += 1
                continue
            end = index + 1
            _append_span(text, spans, start, end)
            index = end
            while index < length and text[index] in " \t":
                index += 1
            start = index
            continue
        index += 1
    _append_span(text, spans, start, length)
    return spans


def _append_span(text: str, spans: list[tuple[int, int]], start: int, end: int) -> None:
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    if start < end:
        spans.append((start, end))


def _is_decimal_dot(text: str, index: int) -> bool:
    return (
        index > 0
        and index + 1 < len(text)
        and text[index - 1].isdigit()
        and text[index + 1].isdigit()
    )


def _is_abbreviation(text: str, index: int) -> bool:
    """True when this period sits inside an abbreviation, not a sentence end.

    A match earlier in the sentence must not swallow a later period. ``e.g.``
    and ``U.S.`` contain more than one period; both stay inside the token.
    """

    start = max(0, index - 16)
    window = text[start : index + 5]
    for match in _ABBREV_RE.finditer(window):
        abs_start = start + match.start()
        abs_end = start + match.end()
        if abs_start <= index < abs_end:
            return True
    return False


def _scan_numeric(text: str) -> list[RiskToken]:
    tokens: list[RiskToken] = []
    index = 0
    length = len(text)
    while index < length:
        if not _can_start(text, index):
            index += 1
            continue
        matched: RiskToken | None = None
        for matcher in (
            _match_currency,
            _match_percent,
            _match_iso_date,
            _match_month_date,
            _match_month_first,
            _match_duration,
            _match_year,
            _match_number,
        ):
            matched = matcher(text, index)
            if matched is not None:
                break
        if matched is None:
            index += 1
            continue
        if matched.end <= index:
            index += 1
            continue
        tokens.append(matched)
        index = matched.end
    return tokens


def _can_start(text: str, index: int) -> bool:
    char = text[index]
    if index == 0:
        return True
    prev = text[index - 1]
    if char in "$€£#":
        return not prev.isalnum()
    if char.isdigit():
        return not (prev.isdigit() or prev == ",")
    if char.isalpha():
        return not prev.isalnum()
    return False


def _match_currency(text: str, index: int) -> RiskToken | None:
    match = _CURRENCY_RE.match(text, index)
    if match is None or match.start() != index:
        return None
    surface = match.group(0)
    amount, currency, unit = _parse_currency(surface)
    return RiskToken(
        kind="currency",
        surface=surface,
        norm=f"currency:{currency}:{amount:g}:{unit or ''}",
        start=match.start(),
        end=match.end(),
        amount=amount,
        unit=unit,
        currency=currency,
    )


def _parse_currency(surface: str) -> tuple[float, str, str | None]:
    unit_match = re.search(r"((?:\s+per\s+[A-Za-z]+)+)\s*$", surface, re.IGNORECASE)
    head = surface
    unit: str | None = None
    if unit_match is not None and re.search(r"\d", surface[: unit_match.start()]):
        unit = re.sub(r"\s+", " ", unit_match.group(1)).strip().lower()
        head = surface[: unit_match.start()]
    number = re.search(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?", head)
    if number is None:
        raise ValueError(f"currency token has no amount: {surface!r}")
    amount = float(number.group(0).replace(",", ""))
    upper = head.upper()
    if "€" in head or "EUR" in upper:
        code = "EUR"
    elif "£" in head or "GBP" in upper:
        code = "GBP"
    else:
        code = "USD"
    return amount, code, unit


def _match_percent(text: str, index: int) -> RiskToken | None:
    match = _PERCENT_RE.match(text, index)
    if match is None or match.start() != index:
        return None
    surface = match.group(0)
    amount = float(surface.replace("%", "").strip())
    return RiskToken(
        kind="percent",
        surface=surface,
        norm=f"percent:{amount:g}",
        start=match.start(),
        end=match.end(),
        amount=amount,
    )


def _match_iso_date(text: str, index: int) -> RiskToken | None:
    match = _ISO_RE.match(text, index)
    if match is None or match.start() != index:
        return None
    iso = parse_iso_date(match.group(0))
    if iso is None:
        return None
    return RiskToken(
        kind="date",
        surface=match.group(0),
        norm=f"date:{iso}",
        start=match.start(),
        end=match.end(),
        iso=iso,
    )


def _date_token(match: re.Match[str]) -> RiskToken | None:
    iso = parse_month_date(match.group(0))
    if iso is None:
        return None
    return RiskToken(
        kind="date",
        surface=match.group(0),
        norm=f"date:{iso}",
        start=match.start(),
        end=match.end(),
        iso=iso,
    )


def _match_month_date(text: str, index: int) -> RiskToken | None:
    match = _MONTH_DATE_RE.match(text, index)
    if match is None or match.start() != index:
        return None
    return _date_token(match)


def _match_month_first(text: str, index: int) -> RiskToken | None:
    match = _MONTH_FIRST_RE.match(text, index)
    if match is None or match.start() != index:
        return None
    return _date_token(match)


def _match_duration(text: str, index: int) -> RiskToken | None:
    match = _DURATION_RE.match(text, index)
    if match is None or match.start() != index:
        return None
    surface = match.group(0)
    parsed = re.fullmatch(
        r"(\d+(?:\.\d+)?)\s+((?:business\s+)?(?:days?|hours?|minutes?|weeks?|months?|years?))",
        surface,
        re.IGNORECASE,
    )
    if parsed is None:
        return None
    amount = float(parsed.group(1))
    unit = re.sub(r"\s+", " ", parsed.group(2)).lower()
    return RiskToken(
        kind="duration",
        surface=surface,
        norm=f"duration:{amount:g}:{unit}",
        start=match.start(),
        end=match.end(),
        amount=amount,
        unit=unit,
    )


def _match_year(text: str, index: int) -> RiskToken | None:
    match = _YEAR_RE.match(text, index)
    if match is None or match.start() != index:
        return None
    amount = float(match.group(0))
    return RiskToken(
        kind="year",
        surface=match.group(0),
        norm=f"year:{int(amount)}",
        start=match.start(),
        end=match.end(),
        amount=amount,
        unit="year",
    )


def _match_number(text: str, index: int) -> RiskToken | None:
    # "#1" is an absolute, not a bare number. Leave it for the absolute scan.
    if index > 0 and text[index - 1] == "#":
        return None
    match = _NUMBER_RE.match(text, index)
    if match is None or match.start() != index:
        return None
    surface = match.group(0)
    amount = float(surface.replace(",", ""))
    return RiskToken(
        kind="number",
        surface=surface,
        norm=f"number:{amount:g}",
        start=match.start(),
        end=match.end(),
        amount=amount,
    )


_RATE_WORDS = frozenset(
    {
        "month",
        "months",
        "monthly",
        "year",
        "years",
        "day",
        "days",
        "hour",
        "hours",
        "minute",
        "minutes",
        "week",
        "weeks",
        "user",
        "users",
        "seat",
        "seats",
        "request",
        "requests",
    }
)


def _rate_word(text: str, end: int) -> bool:
    """'every month' is a rate, not the absolute 'every'."""

    nxt = text[end : end + 24].lstrip().split(" ", 1)[0].strip(".,").lower()
    return nxt in _RATE_WORDS


def _feel_free(text: str, start: int) -> bool:
    """'Feel free' is a courtesy, not the absolute 'free'."""

    return start >= 5 and text[start - 5 : start].lower() == "feel "


def _scan_absolutes(text: str, occupied: list[tuple[int, int]]) -> list[RiskToken]:
    tokens: list[RiskToken] = []
    for match in _ABSOLUTE_RE.finditer(text):
        if _overlaps(match.start(), match.end(), occupied):
            continue
        surface = match.group(0)
        key = re.sub(r"\s+", " ", surface.lower()).strip()
        if key == "free" and _feel_free(text, match.start()):
            continue
        if key in {"all", "every"} and _rate_word(text, match.end()):
            continue
        norm = _ABSOLUTE_LEMMA.get(key, key)
        tokens.append(
            RiskToken(
                kind="absolute",
                surface=surface,
                norm=norm,
                start=match.start(),
                end=match.end(),
            )
        )
    return tokens


def _scan_entities(
    text: str, lexicon: tuple[str, ...], occupied: list[tuple[int, int]]
) -> list[RiskToken]:
    candidates: list[tuple[int, int, str]] = []
    for match in _COMPANY_RE.finditer(text):
        candidates.append((match.start(), match.end(), match.group(0).rstrip(".")))
    for match in _ENTITY_RE.finditer(text):
        candidates.append((match.start(), match.end(), match.group(0)))
    for phrase in lexicon:
        if not phrase:
            continue
        pattern = re.compile(rf"(?<!\w){re.escape(phrase)}(?!\w)")
        for match in pattern.finditer(text):
            candidates.append((match.start(), match.end(), match.group(0)))
    candidates.sort(key=lambda item: (-(item[1] - item[0]), item[0]))
    kept: list[tuple[int, int, str]] = []
    for start, end, surface in candidates:
        if _overlaps(start, end, occupied) or _overlaps(start, end, [(s, e) for s, e, _ in kept]):
            continue
        kept.append((start, end, surface))
    return [
        RiskToken(kind="entity", surface=surface, norm=surface, start=start, end=end)
        for start, end, surface in kept
    ]


def _overlaps(start: int, end: int, spans: list[tuple[int, int]]) -> bool:
    return any(start < span_end and end > span_start for span_start, span_end in spans)
