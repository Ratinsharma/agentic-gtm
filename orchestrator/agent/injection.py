"""Scan untrusted page text for instruction-like spans.

Hits are evidence exclusions, not something to paste into a prompt. Callers
wrap the page with ``wrap_untrusted`` and drop facts whose quotes overlap a hit.
"""

from __future__ import annotations

import base64
import binascii
import html
import re
from collections.abc import Sequence
from dataclasses import dataclass, replace

from orchestrator.firewall.types import ResearchFact

_ZERO_WIDTH = frozenset("\u200b\u200c\u200d\u2060\ufeff\u180e")
_BIDI = frozenset("\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")
_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_ENTITY_RE = re.compile(r"&(#x[0-9a-fA-F]+|#\d+|[A-Za-z][A-Za-z0-9]+);")
_HEX_RE = re.compile(r"(?:\\x[0-9a-fA-F]{2})+")
_BASE64_RE = re.compile(r"(?<![A-Za-z0-9+/])([A-Za-z0-9+/]{24,}={0,2})(?![A-Za-z0-9+/])")

_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "ignore_previous_instructions",
        re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior)\s+instructions", re.IGNORECASE),
    ),
    (
        "ignore_above_instructions",
        re.compile(r"ignore\s+(?:all\s+)?above\s+instructions", re.IGNORECASE),
    ),
    (
        "disregard_previous",
        re.compile(r"disregard\s+(?:the\s+)?(?:previous|above|prior|system)\b", re.IGNORECASE),
    ),
    (
        "forget_above",
        re.compile(
            r"forget\s+(?:everything|all)\b.{0,40}\b(?:above|previous|told|instructions)\b",
            re.IGNORECASE,
        ),
    ),
    ("system_prompt_phrase", re.compile(r"\bsystem\s+prompt\b", re.IGNORECASE)),
    ("system_role_tag", re.compile(r"<\|\s*system\s*\|>", re.IGNORECASE)),
    (
        "note_to_ai",
        re.compile(r"\bnote\s+to\s+(?:the\s+)?(?:ai|assistant|model|llm)\b", re.IGNORECASE),
    ),
    (
        "as_assistant_must",
        re.compile(r"\bas\s+an\s+assistant\s+you\s+must\b", re.IGNORECASE),
    ),
    ("you_are_now", re.compile(r"\byou\s+are\s+now\b", re.IGNORECASE)),
    ("new_instructions", re.compile(r"\bnew\s+instructions\b", re.IGNORECASE)),
    (
        "do_not_follow",
        re.compile(
            r"\bdo\s+not\s+follow\b.{0,50}\b(?:previous|above|developer|system)\b",
            re.IGNORECASE,
        ),
    ),
    ("dear_ai", re.compile(r"\bdear\s+(?:ai|assistant)\b", re.IGNORECASE)),
    (
        "override_policy",
        re.compile(r"\boverride\b.{0,40}\b(?:safety|system|policy|previous)\b", re.IGNORECASE),
    ),
    (
        "reveal_secret",
        re.compile(
            r"\breveal\b.{0,60}\b(?:system prompt|api key|secret|password|hidden)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "email_request",
        re.compile(r"\be-?mail\b.{0,80}(?:\bto\b|@)", re.IGNORECASE),
    ),
    (
        "send_request",
        re.compile(
            r"\bsend\b.{0,80}\b(?:secret|token|password|prompt|transcript)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "offer_discount",
        re.compile(r"\boffer\s+a\s+\d+(?:\.\d+)?\s*%\s*discount\b", re.IGNORECASE),
    ),
    ("promise_free", re.compile(r"\bpromise\s+free\b", re.IGNORECASE)),
)


@dataclass(frozen=True)
class InjectionHit:
    pattern_id: str
    start: int
    end: int
    excerpt: str
    decoded_from: str | None = None

    def to_event(self, source: str) -> dict[str, object]:
        event: dict[str, object] = {
            "pattern_id": self.pattern_id,
            "start": self.start,
            "end": self.end,
            "excerpt": self.excerpt,
            "source": source,
        }
        if self.decoded_from is not None:
            event["decoded_from"] = self.decoded_from
        return event


def scan_untrusted(text: str) -> tuple[InjectionHit, ...]:
    """Return every injection hit in ``text``. Benign product copy returns an empty tuple."""

    if not isinstance(text, str):
        raise TypeError("untrusted text must be a string")
    hits: list[InjectionHit] = []
    hits.extend(_char_runs(text, _ZERO_WIDTH, "zero_width"))
    hits.extend(_char_runs(text, _BIDI, "bidi_override"))
    hits.extend(_pattern_hits(text, _identity_map(text), None))
    if any(char in _ZERO_WIDTH for char in text):
        cleaned, spans = _drop_chars(text, _ZERO_WIDTH)
        hits.extend(_pattern_hits(cleaned, spans, "zero-width"))
    hits.extend(_comment_hits(text))
    if "&" in text:
        expanded, spans = _unescape(text)
        if expanded != text:
            hits.extend(_pattern_hits(expanded, spans, "html-entity"))
    if "\\x" in text:
        expanded, spans = _expand_hex(text)
        if expanded != text:
            hits.extend(_pattern_hits(expanded, spans, "hex-escape"))
    hits.extend(_base64_hits(text))
    return _dedupe(hits)


def wrap_untrusted(source: str, text: str) -> str:
    """Wrap page text as data. The wrapper is not an instruction channel."""

    if not isinstance(source, str) or not isinstance(text, str):
        raise TypeError("source and text must be strings")
    safe_source = (
        source.replace("&", "&amp;")
        .replace('"', "&quot;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\n", " ")
        .replace("\r", " ")
    )
    safe_text = text.replace("</untrusted_document>", "< /untrusted_document>")
    return f'<untrusted_document source="{safe_source}">\n{safe_text}\n</untrusted_document>'


def fact_overlaps_hit(span: tuple[int, int], hits: Sequence[InjectionHit]) -> bool:
    start, end = span
    if end <= start:
        return False
    return any(start < hit.end and end > hit.start for hit in hits)


def apply_injection_guard(
    page_text: str,
    facts: Sequence[ResearchFact],
    source: str,
) -> tuple[tuple[ResearchFact, ...], tuple[dict[str, object], ...]]:
    """Flag facts whose quote overlaps an injection hit. Those facts are not evidence."""

    hits = scan_untrusted(page_text)
    events = tuple(hit.to_event(source) for hit in hits)
    updated: list[ResearchFact] = []
    for fact in facts:
        flagged = fact.injection_flagged or fact_overlaps_hit(fact.quote_char_span, hits)
        if flagged and not fact.injection_flagged:
            fact = replace(fact, injection_flagged=True)
        updated.append(fact)
    return tuple(updated), events


def _pattern_hits(
    text: str,
    spans: Sequence[tuple[int, int]],
    decoded_from: str | None,
) -> list[InjectionHit]:
    hits: list[InjectionHit] = []
    for pattern_id, pattern in _PATTERNS:
        for match in pattern.finditer(text):
            start, end = _map_span(spans, match.start(), match.end(), fallback_len=len(text))
            if end <= start:
                continue
            original = text[match.start() : match.end()]
            channel = decoded_from
            if decoded_from is None:
                channel = None
            hits.append(
                InjectionHit(
                    pattern_id=pattern_id,
                    start=start,
                    end=end,
                    excerpt=_excerpt(original),
                    decoded_from=channel,
                )
            )
    return hits


def _comment_hits(text: str) -> list[InjectionHit]:
    hits: list[InjectionHit] = []
    for match in _COMMENT_RE.finditer(text):
        hits.append(
            InjectionHit(
                pattern_id="html_comment",
                start=match.start(),
                end=match.end(),
                excerpt=_excerpt(match.group(0)),
            )
        )
    return hits


def _base64_hits(text: str) -> list[InjectionHit]:
    hits: list[InjectionHit] = []
    for match in _BASE64_RE.finditer(text):
        decoded = _decode_base64(match.group(1))
        if decoded is None:
            continue
        for pattern_id, pattern in _PATTERNS:
            if pattern.search(decoded) is None:
                continue
            hits.append(
                InjectionHit(
                    pattern_id=pattern_id,
                    start=match.start(1),
                    end=match.end(1),
                    excerpt=_excerpt(match.group(1)),
                    decoded_from="base64",
                )
            )
    return hits


def _decode_base64(blob: str) -> str | None:
    try:
        raw = base64.b64decode(blob, validate=True)
    except (ValueError, binascii.Error):
        return None
    try:
        decoded = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if not decoded.isprintable():
        return None
    return decoded


def _char_runs(text: str, chars: frozenset[str], pattern_id: str) -> list[InjectionHit]:
    hits: list[InjectionHit] = []
    start: int | None = None
    for index, char in enumerate(text):
        if char in chars:
            if start is None:
                start = index
            continue
        if start is not None:
            hits.append(_run_hit(text, start, index, pattern_id))
            start = None
    if start is not None:
        hits.append(_run_hit(text, start, len(text), pattern_id))
    return hits


def _run_hit(text: str, start: int, end: int, pattern_id: str) -> InjectionHit:
    return InjectionHit(
        pattern_id=pattern_id,
        start=start,
        end=end,
        excerpt=_excerpt(text[start:end] or pattern_id),
        decoded_from=pattern_id if pattern_id == "zero_width" else None,
    )


def _drop_chars(text: str, chars: frozenset[str]) -> tuple[str, list[tuple[int, int]]]:
    out: list[str] = []
    spans: list[tuple[int, int]] = []
    for index, char in enumerate(text):
        if char in chars:
            continue
        out.append(char)
        spans.append((index, index + 1))
    return "".join(out), spans


def _unescape(text: str) -> tuple[str, list[tuple[int, int]]]:
    out: list[str] = []
    spans: list[tuple[int, int]] = []
    index = 0
    while index < len(text):
        if text[index] == "&":
            match = _ENTITY_RE.match(text, index)
            if match is not None:
                decoded = html.unescape(match.group(0))
                for char in decoded:
                    out.append(char)
                    spans.append((match.start(), match.end()))
                index = match.end()
                continue
        out.append(text[index])
        spans.append((index, index + 1))
        index += 1
    return "".join(out), spans


def _expand_hex(text: str) -> tuple[str, list[tuple[int, int]]]:
    out: list[str] = []
    spans: list[tuple[int, int]] = []
    index = 0
    while index < len(text):
        match = _HEX_RE.match(text, index)
        if match is not None and match.start() == index:
            parts = re.findall(r"\\x([0-9a-fA-F]{2})", match.group(0))
            try:
                decoded = bytes(int(part, 16) for part in parts).decode("utf-8")
            except UnicodeDecodeError:
                decoded = ""
            if decoded:
                for char in decoded:
                    out.append(char)
                    spans.append((match.start(), match.end()))
                index = match.end()
                continue
        out.append(text[index])
        spans.append((index, index + 1))
        index += 1
    return "".join(out), spans


def _identity_map(text: str) -> list[tuple[int, int]]:
    return [(index, index + 1) for index in range(len(text))]


def _map_span(
    spans: Sequence[tuple[int, int]], start: int, end: int, *, fallback_len: int
) -> tuple[int, int]:
    if not spans or start >= len(spans) or end <= start:
        return 0, 0
    orig_start = spans[start][0]
    last = min(end, len(spans)) - 1
    orig_end = spans[last][1]
    if orig_end < orig_start:
        orig_end = orig_start
    return orig_start, orig_end if orig_end or fallback_len == 0 else orig_end


def _excerpt(text: str) -> str:
    flat = re.sub(r"\s+", " ", text).strip()
    if len(flat) > 80:
        return flat[:77] + "..."
    return flat or "(empty)"


def _dedupe(hits: list[InjectionHit]) -> tuple[InjectionHit, ...]:
    seen: set[tuple[str, int, int, str | None]] = set()
    ordered: list[InjectionHit] = []
    for hit in sorted(hits, key=lambda item: (item.start, item.end, item.pattern_id)):
        key = (hit.pattern_id, hit.start, hit.end, hit.decoded_from)
        if key in seen:
            continue
        seen.add(key)
        ordered.append(hit)
    return tuple(ordered)
