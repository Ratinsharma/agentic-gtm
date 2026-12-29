"""Research-fact construction. The page hash covers the whole source, not the quote."""

from __future__ import annotations

import hashlib

from orchestrator.firewall.injection import page_is_untrusted
from orchestrator.firewall.types import ResearchFact


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def research_fact_from_page(
    *,
    fact_id: str,
    entity: str,
    attribute: str,
    quote: str,
    page_text: str,
    source_url: str,
    injection_flagged: bool = False,
) -> ResearchFact:
    """Build a fact whose quote is an exact slice of ``page_text``."""

    if quote not in page_text:
        raise ValueError("quote is not a verbatim slice of the page")
    start = page_text.index(quote)
    # One injection hit anywhere in the page drops the quote, even a clean slice.
    flagged = injection_flagged or page_is_untrusted(page_text)
    return ResearchFact(
        fact_id=fact_id,
        entity=entity,
        attribute=attribute,
        quote=quote,
        source_url=source_url,
        source_sha256=sha256_text(page_text),
        quote_char_span=(start, start + len(quote)),
        injection_flagged=flagged,
    )
