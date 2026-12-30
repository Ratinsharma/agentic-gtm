"""Deterministic verdicts for claim sentences.

Default deny. An exact live claim can support on the rules alone. A
paraphrase is supported only when the hard checks pass and a local
entailment model also labels the pair as entailment. The model cannot
approve a sentence the hard checks rejected. If the local model is missing,
a paraphrase stays blocked and the receipt names the setup command.
``AGTM_NLI_DISABLE=1`` is the measured model-off path.

A web quote supports nothing until ``human_confirmed`` is set. An expired
claim and a claim that conflicts on the same attribute cannot support.

``lexical_jaccard`` remains for the prospect-event grader. It is not the
support gate.
"""

from __future__ import annotations

import re
from datetime import date

from orchestrator.firewall.entailment import (
    Agreement,
    agreement,
    contradiction_veto,
    entailment_min,
    model_block_reason,
)
from orchestrator.firewall.extract import extract_draft, extract_risk_tokens, prepare_surface
from orchestrator.firewall.facts import sha256_text
from orchestrator.firewall.injection import page_is_untrusted
from orchestrator.firewall.types import (
    ApprovedClaim,
    ApprovedPack,
    Receipt,
    ResearchFact,
    RiskToken,
    Sentence,
    SentenceKind,
    SourceType,
    Verdict,
)
from orchestrator.firewall.values import (
    NUMERIC_KINDS,
    bounded_surface,
    canon_amount,
    duration_minutes,
    norm_unit,
    units_compatible,
    value_covers_token,
)

LEXICAL_JACCARD_MIN = 0.55
ALIGN_RECALL_MIN = 0.80
ALIGN_MARGIN = 0.10
RESEARCH_RECALL_MIN = 0.72
CONFLICT_COVERAGE_MIN = 0.75
RULES_MODEL = "rules"
RULES_VERSION = "1"

_STOP = frozenset(
    """
    a an the of to and or for in on with is are be this that our your we it as at by from
    was were been being its their his her they them you i me my do does did has have had
    but if so not no never own per each via within under also still just than then into
    onto over about after before during one what when which who whom whose there here
    such other another same plan data information details single where how can may
    through long these those very more most some any all every
    come comes run runs send sends file count group allowance number subscription
    traffic period stay stays sit sits hold holds held keep keeps kept
    use uses used using people work works figure carry carries
    date began become became available exist exists describe describes state stated states
    span version finish finishes last lasts need needs onboard onboarding answer answers
    hear hears reach reaches window protected cipher guarantee guarantees guaranteed
    align aligned alignment record records recorded
    workspace workspaces back out
    """.split()
)
_SYN_GROUPS = {
    "cost": "cost costs priced price pricing charge charges charged bill billed billing list listed lists",
    "include": "include includes included including",
    "allow": "allow allows allowed permit permits cap caps limit limits",
    "keep": "retain retains retained retention",
    "store": "store stores stored storage",
    "encrypt": "encrypt encrypts encrypted encryption",
    "train": "train trains trained training",
    "support": "support supports supported",
    "sync": "sync syncs synced synchronize synchronise synchronizes synchronises",
    "reply": "reply replies replied",
    "user": "user users seat seats account accounts",
    "month": "month months monthly",
    "year": "year years yearly annual annually",
    "day": "day days",
    "hour": "hour hours",
    "dollar": "dollar dollars usd",
    "percent": "percent percentage",
    "region": "region regions",
    "content": "content contents",
    "customer": "customer customers",
    "model": "model models",
    "log": "log logs",
    "audit": "audit audits",
    "request": "request requests",
    "minute": "minute minutes",
    "sentence": "sentence sentences",
    "sign": "sign signs signing",
    "ship": "ship ships shipped",
    "offer": "offer offers offered offering",
    "cover": "cover covers covered",
    "employ": "employ employs employed working",
}
_SYN = {
    word: key
    for key, words in _SYN_GROUPS.items()
    for word in words.split()
}
_MULTI = {
    "ship": frozenset({"ship", "include"}),
    "offer": frozenset({"offer", "support"}),
    "cover": frozenset({"include", "support"}),
    "sso": frozenset({"sso", "sign"}),
}
_ONES = {
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
    "seventy": 70, "eighty": 80, "ninety": 90,
}
_SCALES = {"hundred": 100, "thousand": 1000}
_NUMBER_WORDS = frozenset([*_ONES, *_TENS, *_SCALES, "one"])
_MONTH_NAMES = frozenset(
    "january february march april may june july august september october november december".split()
)
_NEG_RE = re.compile(
    r"\b(?:not|never|without|cannot|neither|nor)\b|n't\b|\bno\b(?!\s*\.)|\bout of\b",
    re.IGNORECASE,
)
# "no more than 4" is a bound, not a denial. Strip it before the polarity test.
_BOUND_PHRASE = re.compile(r"\bno\s+(?:more|less|fewer)\s+than\b", re.IGNORECASE)
_TRANSFER_RE = re.compile(
    r"\b(?:sync(?:s|ed|ing)?|synchron\w*|send(?:s|ing)?|sent|"
    r"receive|receiv\w*|import\w*|export\w*|push\w*|pull\w*)\b",
    re.IGNORECASE,
)
_DIRECTION_RE = re.compile(r"\b(?:into|onto|from|to|toward|towards)\b", re.IGNORECASE)
_SPLIT_RE = re.compile(
    r"\s*(?:;|,?\s*\bwhich\b|\bbut\b|\balthough\b|\bthough\b|\bwhereas\b|"
    r"\bhowever\b|\bbecause\b|\bsince\b|\bgiven\b|\bbesides\b|\bwhile\b|"
    r"\bin addition to\b|\balong with\b|\bnow that\b)\s*",
    re.IGNORECASE,
)
_HYPHEN_NUM = re.compile(
    r"\b(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)-"
    r"(one|two|three|four|five|six|seven|eight|nine)\b",
    re.IGNORECASE,
)
_MODIFIER = (
    "no more than|no less than|no fewer than|more than|less than|"
    "greater than|fewer than|at least|at most|up to|within|"
    "approximately|nearly|almost|around|about|over|under|only|exactly"
)
_MODIFIER_BEFORE = re.compile(
    rf"\b({_MODIFIER})\b(?:\s+[a-z]+){{0,2}}\s+(\d+(?:\.\d+)?)"
    rf"(?:\s+((?:business\s+)?(?:minutes?|hours?|days?|weeks?|months?|years?)))?",
    re.IGNORECASE,
)
_SCALE_WORD = {
    "double": "double",
    "doubled": "double",
    "triple": "triple",
    "tripled": "triple",
    "quadruple": "quadruple",
    "quadrupled": "quadruple",
    "halve": "half",
    "halved": "half",
    "tenfold": "tenfold",
}
_MOD_NORM = {
    "more than": "gt",
    "greater than": "gt",
    "over": "gt",
    "less than": "lt",
    "fewer than": "lt",
    "under": "lt",
    "at least": "ge",
    "no less than": "ge",
    "no fewer than": "ge",
    "at most": "le",
    "no more than": "le",
    "up to": "le",
    "within": "le",
    "about": "approx",
    "around": "approx",
    "approximately": "approx",
    "nearly": "approx",
    "almost": "approx",
    "only": "only",
    "exactly": "exact",
}
_ORG_RE = re.compile(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\b")
_WORD_RE = re.compile(r"[a-z0-9]+")
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")
_SHA256_RE = re.compile(r"[a-f0-9]{64}\Z")


def lexical_jaccard(left: str, right: str) -> float:
    """Jaccard overlap of content tokens, including numbers.

    The prospect-event grader still uses this. Support does not.
    """

    return _jaccard(_raw_tokens(left), _raw_tokens(right))


def verify_sentences(
    sentences: tuple[Sentence, ...] | list[Sentence],
    pack: ApprovedPack,
    facts: tuple[ResearchFact, ...] | list[ResearchFact] = (),
    today: str | None = None,
) -> tuple[Receipt, ...]:
    receipts: list[Receipt] = []
    for sentence in sentences:
        if sentence.kind is not SentenceKind.CLAIM:
            continue
        receipts.append(verify_claim(sentence, pack, facts, today=today))
    return tuple(receipts)


def verify_claim(
    sentence: Sentence,
    pack: ApprovedPack,
    facts: tuple[ResearchFact, ...] | list[ResearchFact] = (),
    today: str | None = None,
) -> Receipt:
    today_iso = _clock(today)
    if sentence.unsafe_controls:
        return _bare(sentence.text, "bidirectional control characters make this sentence untrusted")
    if page_is_untrusted(sentence.text):
        return _bare(sentence.text, "injection in the sentence makes it untrusted")

    exact = _exact_live(sentence.text, pack, today_iso)
    if exact is not None:
        receipt = _approved(
            sentence.text,
            exact,
            Verdict.SUPPORTED,
            f"exact live claim {exact.id}",
        )
        return _apply_veto(receipt, exact.text)

    parts = [part.strip() for part in _SPLIT_RE.split(sentence.text) if part.strip()]
    if len(parts) > 1:
        return _combine_clauses(sentence.text, parts, pack, tuple(facts), today_iso)
    return _judge(sentence, pack, tuple(facts), today_iso)


def _combine_clauses(
    original: str,
    parts: list[str],
    pack: ApprovedPack,
    facts: tuple[ResearchFact, ...],
    today: str,
) -> Receipt:
    lexicon = tuple(dict.fromkeys((*pack.lexicon(), *(fact.entity for fact in facts))))
    judged: list[Receipt] = []
    for part in parts:
        extracted = extract_draft(part, lexicon)
        if not extracted:
            continue
        clause = extracted[0]
        if clause.unsafe_controls:
            return _bare(original, "bidirectional control characters make this sentence untrusted")
        if clause.kind is not SentenceKind.CLAIM:
            continue
        judged.append(_retarget(_judge(clause, pack, facts, today), original))
    if not judged:
        return _bare(original, "no clause is supported")
    for verdict in (Verdict.CONTRADICTED, Verdict.UNSUPPORTED):
        for receipt in judged:
            if receipt.verdict is verdict:
                return receipt
    return judged[0]


def _judge(
    sentence: Sentence,
    pack: ApprovedPack,
    facts: tuple[ResearchFact, ...],
    today: str,
) -> Receipt:
    supported = _best_support(sentence, pack, today)
    if supported is not None:
        claim, agreed = supported
        if agreed is None:
            receipt = _approved(
                sentence.text,
                claim,
                Verdict.SUPPORTED,
                f"exact live claim {claim.id}",
            )
            return _apply_veto(receipt, claim.text)
        return _approved(
            sentence.text,
            claim,
            Verdict.SUPPORTED,
            f"hard checks and {agreed.model} entailment {agreed.score:.2f} match {claim.id}",
            model=agreed.model,
            model_version=agreed.version,
        )

    conflict = _best_conflict(sentence, pack, today)
    if conflict is not None:
        return _approved(
            sentence.text,
            conflict,
            Verdict.CONTRADICTED,
            f"number, unit, or polarity conflicts with {conflict.id}",
        )

    research = _research_verdict(sentence, facts)
    if research is not None:
        return research

    missing = _paraphrase_blocked_reason(sentence, pack, today)
    if missing is not None:
        return _bare(sentence.text, missing)

    dead = _dead_near_miss(sentence, pack, today)
    if dead is not None:
        return _bare(sentence.text, dead)
    return _bare(
        sentence.text,
        "no live approved claim or clean research quote supports this sentence",
    )


def _best_support(
    sentence: Sentence, pack: ApprovedPack, today: str
) -> tuple[ApprovedClaim, Agreement | None] | None:
    index = _distinctive(pack)
    best: tuple[ApprovedClaim, Agreement] | None = None
    for claim in _live_claims(pack, today):
        if not _hard_ok(sentence, claim, index, pack.product):
            continue
        if _same_text(sentence.text, claim.text):
            return (claim, None)
        found = agreement(claim.text, sentence.text)
        if (
            found is None
            or found.label != "entailment"
            or found.score < entailment_min()
        ):
            continue
        if best is None or claim.id < best[0].id:
            best = (claim, found)
    return best


def _paraphrase_blocked_reason(
    sentence: Sentence, pack: ApprovedPack, today: str
) -> str | None:
    """Hard checks passed for a live claim, but the local model cannot score it."""

    reason = model_block_reason()
    if not reason:
        return None
    index = _distinctive(pack)
    for claim in _live_claims(pack, today):
        if _hard_ok(sentence, claim, index, pack.product) and not _same_text(
            sentence.text, claim.text
        ):
            return reason
    return None


def _hard_ok(
    sentence: Sentence,
    claim: ApprovedClaim,
    index: dict[str, frozenset[str]],
    product: str,
) -> bool:
    """Structural checks. These do not approve a paraphrase by themselves."""

    if not _entity_ok(sentence.text, claim, index):
        return False
    if not _direction_ok(sentence.text, claim.text):
        return False
    if _negated(sentence.text) != _negated(claim.text):
        return False
    if not _absolutes_ok(sentence, claim.text):
        return False
    if not _numbers_ok(sentence, claim):
        return False
    if not _word_amounts_ok(sentence.text, claim.text, claim):
        return False
    if not _modifiers_ok(sentence.text, claim.text):
        return False
    if not _scales_ok(sentence.text, claim.text):
        return False
    return _anchor_ok(sentence.text, claim.text, product)


def _claim_supports(
    sentence: Sentence,
    claim: ApprovedClaim,
    index: dict[str, frozenset[str]],
    product: str,
) -> bool:
    if not _hard_ok(sentence, claim, index, product):
        return False
    if _same_text(sentence.text, claim.text):
        return True
    found = agreement(claim.text, sentence.text)
    return found is not None and found.label == "entailment" and found.score >= entailment_min()


def _best_conflict(
    sentence: Sentence, pack: ApprovedPack, today: str
) -> ApprovedClaim | None:
    index = _distinctive(pack)
    live = _live_claims(pack, today)
    if any(_hard_ok(sentence, claim, index, pack.product) for claim in live):
        return None
    best: tuple[float, str, ApprovedClaim] | None = None
    for claim in _live_claims(pack, today):
        if not _entity_ok(sentence.text, claim, index):
            continue
        if not _strict_anchor(sentence.text, claim.text, pack.product):
            continue
        if _absolutes_ok(sentence, claim.text) and _numbers_ok(sentence, claim):
            if _negated(sentence.text) == _negated(claim.text):
                continue
        ratio = _coverage(sentence.text, claim.text)
        if ratio < CONFLICT_COVERAGE_MIN:
            continue
        if not _numbers_ok(sentence, claim) or _negated(sentence.text) != _negated(claim.text):
            if best is None or ratio > best[0] or (ratio == best[0] and claim.id < best[1]):
                best = (ratio, claim.id, claim)
    if best is None:
        return None
    return best[2]


def _dead_near_miss(sentence: Sentence, pack: ApprovedPack, today: str) -> str | None:
    index = _distinctive(pack)
    conflicts = _conflicting_ids(pack)
    for claim in pack.claims:
        if claim in _live_claims(pack, today):
            continue
        if not _claim_supports(sentence, claim, index, pack.product) and not _same_text(
            sentence.text, claim.text
        ):
            continue
        if claim.id in conflicts:
            return f"claim {claim.id} conflicts with another approved claim"
        if claim.expires and claim.expires < today:
            return f"claim {claim.id} expired on {claim.expires}"
    return None


def _exact_live(text: str, pack: ApprovedPack, today: str) -> ApprovedClaim | None:
    for claim in _live_claims(pack, today):
        if _same_text(text, claim.text):
            return claim
    return None


def _live_claims(pack: ApprovedPack, today: str) -> tuple[ApprovedClaim, ...]:
    conflicts = _conflicting_ids(pack)
    live: list[ApprovedClaim] = []
    for claim in pack.claims:
        if claim.id in conflicts:
            continue
        if claim.expires and claim.expires < today:
            continue
        live.append(claim)
    return tuple(live)


def _conflicting_ids(pack: ApprovedPack) -> frozenset[str]:
    grouped: dict[str, list[ApprovedClaim]] = {}
    for claim in pack.claims:
        if not claim.attribute:
            continue
        grouped.setdefault(claim.attribute, []).append(claim)
    bad: set[str] = set()
    for group in grouped.values():
        signatures = {_value_signature(claim) for claim in group}
        if len(signatures) > 1:
            bad.update(claim.id for claim in group)
    return frozenset(bad)


def _value_signature(claim: ApprovedClaim) -> tuple[tuple[str, str, str], ...]:
    parts: list[tuple[str, str, str]] = []
    for value in claim.values:
        amount = "" if value.amount is None else f"{value.amount:.4f}"
        parts.append((value.kind, amount, value.unit or value.iso or ""))
    return tuple(sorted(parts))


def _research_verdict(
    sentence: Sentence, facts: tuple[ResearchFact, ...]
) -> Receipt | None:
    support: ResearchFact | None = None
    conflict: ResearchFact | None = None
    for fact in facts:
        if not _fact_usable(fact):
            continue
        if fact.entity not in sentence.text or fact.entity not in fact.quote:
            continue
        if _research_supports(sentence, fact) and support is None:
            support = fact
        elif _research_conflicts(sentence, fact) and conflict is None:
            conflict = fact
    if support is not None:
        found = None
        reason = f"clean research quote {support.fact_id}"
        if not _same_text(sentence.text, support.quote):
            found = agreement(support.quote, sentence.text)
            if found is not None:
                reason = (
                    f"hard checks and {found.model} entailment {found.score:.2f} "
                    f"match research fact {support.fact_id}"
                )
        receipt = _research(
            sentence.text,
            support,
            Verdict.SUPPORTED,
            reason,
            model=None if found is None else found.model,
            model_version=None if found is None else found.version,
        )
        if found is not None:
            return receipt
        return _apply_veto(receipt, support.quote)
    if conflict is not None:
        return _research(
            sentence.text,
            conflict,
            Verdict.CONTRADICTED,
            f"number or polarity conflicts with research fact {conflict.fact_id}",
        )
    return None


def _research_supports(sentence: Sentence, fact: ResearchFact) -> bool:
    if _foreign_org(sentence.text, fact.quote):
        return False
    if not _direction_ok(sentence.text, fact.quote):
        return False
    if _negated(sentence.text) != _negated(fact.quote):
        return False
    if not _absolutes_ok(sentence, fact.quote):
        return False
    if not _quote_numbers_ok(sentence, fact.quote):
        return False
    if not _word_amounts_ok(sentence.text, fact.quote, None):
        return False
    if not _modifiers_ok(sentence.text, fact.quote):
        return False
    if not _scales_ok(sentence.text, fact.quote):
        return False
    if not _anchor_ok(sentence.text, fact.quote, fact.entity):
        return False
    if _same_text(sentence.text, fact.quote):
        return True
    found = agreement(fact.quote, sentence.text)
    return found is not None and found.label == "entailment" and found.score >= entailment_min()


def _research_conflicts(sentence: Sentence, fact: ResearchFact) -> bool:
    if _foreign_org(sentence.text, fact.quote):
        return False
    if _coverage(sentence.text, fact.quote) < CONFLICT_COVERAGE_MIN:
        return False
    return _negated(sentence.text) != _negated(fact.quote) or not _quote_numbers_ok(
        sentence, fact.quote
    )


def _fact_usable(fact: ResearchFact) -> bool:
    if not fact.human_confirmed:
        return False
    if fact.injection_flagged or page_is_untrusted(fact.quote):
        return False
    if not fact.entity or not fact.quote:
        return False
    return _SHA256_RE.fullmatch(fact.source_sha256) is not None


def _entity_ok(text: str, claim: ApprovedClaim, index: dict[str, frozenset[str]]) -> bool:
    tokens = set(_WORD_RE.findall(text.lower()))
    claim_tokens = set(_WORD_RE.findall(claim.text.lower()))
    for token, entities in index.items():
        if token not in tokens or token in claim_tokens:
            continue
        if not any(entity in claim.entities for entity in entities):
            return False
    required = [
        token
        for token, entities in index.items()
        if any(entity in claim.entities for entity in entities)
    ]
    if required and not any(token in tokens for token in required):
        return False
    return True


def _distinctive(pack: ApprovedPack) -> dict[str, frozenset[str]]:
    product = set(_WORD_RE.findall(pack.product.lower()))
    index: dict[str, set[str]] = {}
    for claim in pack.claims:
        for entity in claim.entities:
            for token in _WORD_RE.findall(entity.lower()):
                if token in product or token in _STOP or len(token) < 4:
                    continue
                index.setdefault(token, set()).add(entity)
    return {token: frozenset(names) for token, names in index.items()}


def _direction_ok(sentence: str, evidence: str) -> bool:
    if _TRANSFER_RE.search(sentence) is None:
        return True
    sent = {match.group(0).lower() for match in _DIRECTION_RE.finditer(sentence)}
    evid = {match.group(0).lower() for match in _DIRECTION_RE.finditer(evidence)}
    return sent <= evid


def _negated(text: str) -> bool:
    return _NEG_RE.search(_BOUND_PHRASE.sub(" ", text)) is not None


def _absolutes_ok(sentence: Sentence, evidence: str) -> bool:
    evidence_norms = {
        token.norm for token in extract_risk_tokens(evidence) if token.kind == "absolute"
    }
    sent_norms = {token.norm for token in sentence.risk_tokens if token.kind == "absolute"}
    return sent_norms <= evidence_norms


def _numbers_ok(sentence: Sentence, claim: ApprovedClaim) -> bool:
    for token in sentence.risk_tokens:
        if token.kind not in NUMERIC_KINDS:
            continue
        if not _numeric_covered(token, claim):
            return False
    return True


def _numeric_covered(token: object, claim: ApprovedClaim) -> bool:
    from orchestrator.firewall.types import RiskToken

    if not isinstance(token, RiskToken):
        return False
    if any(value_covers_token(token, value) for value in claim.values):
        return True
    return bounded_surface(token.surface, claim.text)


def _quote_numbers_ok(sentence: Sentence, quote: str) -> bool:
    for token in sentence.risk_tokens:
        if token.kind not in NUMERIC_KINDS:
            continue
        if not bounded_surface(token.surface, quote):
            return False
    return True


def _foreign_org(sentence: str, evidence: str) -> bool:
    for match in _ORG_RE.finditer(sentence):
        if match.group(0) not in evidence:
            return True
    return False


def _words(text: str) -> list[str]:
    lowered = text.lower().replace("us$", " dollar ")
    lowered = lowered.replace("€", " euro ").replace("£", " pound ").replace("$", " dollar ")
    lowered = lowered.replace("%", " percent ")
    lowered = lowered.replace("'s", " ").replace("\u2019s", " ")
    return _WORD_RE.findall(lowered)


def _plural_stem(token: str) -> str:
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def _senses(token: str) -> frozenset[str]:
    key = _SYN.get(token)
    if key is None:
        stem = _plural_stem(token)
        key = _SYN.get(stem, stem)
    extra = _MULTI.get(key)
    if extra is not None:
        return extra
    return frozenset({key})


def _skip_word(word: str, nxt: str | None) -> bool:
    if word in _STOP or word.isdigit() or word in _NUMBER_WORDS or word == "s":
        return True
    return word == "us" and nxt in {"dollar", "dollars"}


def _sense_union(text: str) -> set[str]:
    raw = _words(text)
    out: set[str] = set()
    for index, token in enumerate(raw):
        nxt = raw[index + 1] if index + 1 < len(raw) else None
        if _skip_word(token, nxt):
            continue
        out.update(_senses(token))
    return out


def _month_dated(text: str) -> bool:
    names = (
        "january|february|march|april|may|june|july|august|"
        "september|october|november|december"
    )
    return re.search(
        rf"\b\d{{1,2}}\s+(?:{names})\s+\d{{4}}\b|\b(?:{names})\s+\d{{1,2}},?\s+\d{{4}}\b",
        text.lower(),
    ) is not None


def _anchor_ok(sentence: str, evidence: str, product: str) -> bool:
    """At least one content stem is shared, ignoring the product name.

    Stops a model from approving a sentence that never mentions the claim.
    """

    skip = _sense_union(product)
    sent = _sense_union(sentence) - skip
    evid = _sense_union(evidence) - skip
    if not sent:
        return bool(re.search(r"\d", sentence))
    return bool(sent & evid)


def _strict_anchor(sentence: str, evidence: str, product: str) -> bool:
    """Conflict needs a shared content stem. A product name is not enough."""

    skip = _sense_union(product)
    sent = _sense_union(sentence) - skip
    evid = _sense_union(evidence) - skip
    return bool(sent and sent & evid)


def _scales_ok(sentence: str, evidence: str) -> bool:
    def norms(text: str) -> set[str]:
        found: set[str] = set()
        for token in _WORD_RE.findall(text.lower()):
            norm = _SCALE_WORD.get(token)
            if norm is not None:
                found.add(norm)
        return found

    return norms(sentence) <= norms(evidence)


def _modifiers_ok(sentence: str, evidence: str) -> bool:
    """A quantity hedge next to a number must already be on the evidence."""

    return _quantity_mods(sentence) <= _quantity_mods(evidence)


def _mod_key(amount: float, unit: str | None) -> str:
    """Same bound on the same duration compares equal across units.

    Minute, hour, day, and week convert. A business unit does not.
    A bare number stays a bare number, so "at most 4" is not "at most 4 hours".
    """

    if unit is None:
        return f"n:{canon_amount(amount)}"
    minutes = duration_minutes(amount, unit)
    if minutes is None:
        norm = norm_unit(unit) or unit
        return f"raw:{canon_amount(amount)}:{norm}"
    return f"min:{canon_amount(minutes)}"


def _quantity_mods(text: str) -> set[tuple[str, str]]:
    found: set[tuple[str, str]] = set()
    for match in _MODIFIER_BEFORE.finditer(text.lower()):
        kind = _MOD_NORM.get(match.group(1).lower())
        if kind is None:
            continue
        found.add((kind, _mod_key(float(match.group(2)), match.group(3))))
    return found


def _gap(sentence: str, evidence: str) -> set[str]:
    evid = _sense_union(evidence)
    dated = _month_dated(sentence)
    raw = _words(sentence)
    missing: set[str] = set()
    for index, word in enumerate(raw):
        nxt = raw[index + 1] if index + 1 < len(raw) else None
        if _skip_word(word, nxt):
            continue
        if dated and (word in _MONTH_NAMES or word == "day"):
            continue
        if _senses(word) & evid:
            continue
        missing.add(word)
    return missing


_SMALL = {**_ONES, **_TENS, "one": 1, "zero": 0}
_DURATION_UNIT = {
    "minute": "minute",
    "minutes": "minute",
    "hour": "hour",
    "hours": "hour",
    "day": "day",
    "days": "day",
    "week": "week",
    "weeks": "week",
    "month": "month",
    "months": "month",
    "year": "year",
    "years": "year",
}
_DIGIT_DURATION = re.compile(
    r"(\d+(?:\.\d+)?)\s+((?:business\s+)?(?:minutes?|hours?|days?|weeks?|months?|years?))",
    re.IGNORECASE,
)


def _fold_hyphen(text: str) -> str:
    def repl(match: re.Match[str]) -> str:
        total = _TENS[match.group(1).lower()] + _ONES[match.group(2).lower()]
        return f" num{total} "

    return _HYPHEN_NUM.sub(repl, text)


def _number_word_value(word: str) -> float | None:
    if word in _SMALL:
        return float(_SMALL[word])
    if word.startswith("num") and word[3:].isdigit():
        return float(word[3:])
    return None


def _read_phrase(raw: list[str], index: int) -> tuple[float | None, int]:
    word = raw[index]
    if word == "one":
        nxt = raw[index + 1] if index + 1 < len(raw) else ""
        if nxt not in _SCALES and nxt != "point":
            return None, index
    if _number_word_value(word) is None:
        return None, index
    total = 0.0
    current = 0.0
    cursor = index
    while cursor < len(raw):
        token = raw[cursor]
        if token == "point" and (current or total):
            if cursor + 1 >= len(raw):
                break
            frac = _number_word_value(raw[cursor + 1])
            if frac is None:
                break
            text = str(int(frac)) if abs(frac - round(frac)) < 1e-9 else str(frac)
            digits = len(text.replace(".", "").lstrip("-")) or 1
            current += frac / (10**digits)
            cursor += 2
            break
        if token in _SCALES and (current or cursor == index):
            scale = float(_SCALES[token])
            current = (current or 1.0) * scale
            cursor += 1
            if scale >= 1000:
                total += current
                current = 0.0
            continue
        small = _number_word_value(token)
        if small is None or small >= 1000:
            break
        if current and current % 10 != 0:
            break
        current += small
        cursor += 1
    if cursor == index:
        return None, index
    return total + current, cursor


def _read_unit(raw: list[str], index: int) -> tuple[str | None, int]:
    if index >= len(raw):
        return None, index
    if raw[index] == "business" and index + 1 < len(raw) and raw[index + 1] in _DURATION_UNIT:
        return f"business {_DURATION_UNIT[raw[index + 1]]}", index + 2
    if raw[index] in _DURATION_UNIT:
        return _DURATION_UNIT[raw[index]], index + 1
    return None, index


def _spelled_quantities(text: str) -> list[tuple[float, str | None]]:
    raw = _words(_fold_hyphen(text))
    found: list[tuple[float, str | None]] = []
    index = 0
    while index < len(raw):
        amount, end = _read_phrase(raw, index)
        if amount is None:
            index += 1
            continue
        unit, end = _read_unit(raw, end)
        found.append((amount, unit))
        index = end
    return found


def _close(left: float, right: float) -> bool:
    return abs(left - right) < 1e-6


def _same_duration(left: float, left_unit: str, right: float, right_unit: str) -> bool:
    left_minutes = duration_minutes(left, left_unit)
    right_minutes = duration_minutes(right, right_unit)
    if left_minutes is not None and right_minutes is not None:
        return _close(left_minutes, right_minutes)
    if not _close(left, right):
        return False
    return units_compatible(left_unit, right_unit)


def _bare_known(amount: float, evidence: str, claim: ApprovedClaim | None) -> bool:
    known = {float(match) for match in re.findall(r"\d+(?:\.\d+)?", evidence)}
    known.update(item for item, unit in _spelled_quantities(evidence) if unit is None)
    if claim is not None:
        known.update(value.amount for value in claim.values if value.amount is not None)
    return any(_close(amount, item) for item in known)


def _duration_known(amount: float, unit: str, evidence: str, claim: ApprovedClaim | None) -> bool:
    token = RiskToken(kind="duration", surface=unit, norm=unit, start=0, end=0, amount=amount, unit=unit)
    if claim is not None and any(value_covers_token(token, value) for value in claim.values):
        return True
    for match in _DIGIT_DURATION.finditer(evidence):
        if _same_duration(amount, unit, float(match.group(1)), match.group(2)):
            return True
    for ev_amount, ev_unit in _spelled_quantities(evidence):
        if ev_unit is not None and _same_duration(amount, unit, ev_amount, ev_unit):
            return True
    return False


def _word_amounts_ok(sentence: str, evidence: str, claim: ApprovedClaim | None) -> bool:
    for amount, unit in _spelled_quantities(sentence):
        if unit is None:
            if not _bare_known(amount, evidence, claim):
                return False
        elif not _duration_known(amount, unit, evidence, claim):
            return False
    return True


def _content(text: str) -> set[str]:
    return _sense_union(text)


def _coverage(sentence: str, evidence: str) -> float:
    raw = _words(sentence)
    checked = [
        token
        for index, token in enumerate(raw)
        if not _skip_word(token, raw[index + 1] if index + 1 < len(raw) else None)
    ]
    if not checked:
        return 0.0
    missing = _gap(sentence, evidence)
    return (len(checked) - len(missing)) / len(checked)


def _same_text(left: str, right: str) -> bool:
    return _squash(left) == _squash(right)


def _squash(text: str) -> str:
    cleaned, _ = prepare_surface(text)
    return re.sub(r"\s+", " ", cleaned).strip().rstrip(".").lower()


def _raw_tokens(text: str) -> set[str]:
    lowered = text.lower().replace("us$", " usd ")
    lowered = lowered.replace("€", " eur ").replace("£", " gbp ").replace("$", " usd ")
    lowered = lowered.replace("%", " percent ")
    lowered = re.sub(r"[^a-z0-9]+", " ", lowered)
    return {token for token in lowered.split() if token and token not in _STOP}


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def _clock(today: str | None) -> str:
    if today is None:
        return date.today().isoformat()
    if _DATE_RE.fullmatch(today) is None:
        raise ValueError("today must be YYYY-MM-DD")
    return today


def _apply_veto(receipt: Receipt, premise: str) -> Receipt:
    if receipt.verdict is not Verdict.SUPPORTED or not premise:
        return receipt
    veto = contradiction_veto(premise, receipt.claim_text)
    if veto is None:
        return receipt
    return Receipt(
        claim_text=receipt.claim_text,
        verdict=Verdict.CONTRADICTED,
        reason=f"local entailment veto {veto.model} {veto.label} {veto.score:.2f}",
        source_type=receipt.source_type,
        source_id=receipt.source_id,
        url=receipt.url,
        quote=receipt.quote,
        quote_char_span=receipt.quote_char_span,
        source_sha256=receipt.source_sha256,
        model=veto.model,
        model_version=veto.version,
    )


def _approved(
    text: str,
    claim: ApprovedClaim,
    verdict: Verdict,
    reason: str,
    model: str | None = None,
    model_version: str | None = None,
) -> Receipt:
    return Receipt(
        claim_text=text,
        verdict=verdict,
        reason=reason,
        source_type=SourceType.APPROVED_CLAIM,
        source_id=claim.id,
        url=claim.source_url,
        quote=claim.text,
        quote_char_span=(0, len(claim.text)),
        source_sha256=sha256_text(claim.text),
        model=model or RULES_MODEL,
        model_version=model_version or RULES_VERSION,
    )


def _research(
    text: str,
    fact: ResearchFact,
    verdict: Verdict,
    reason: str,
    model: str | None = None,
    model_version: str | None = None,
) -> Receipt:
    return Receipt(
        claim_text=text,
        verdict=verdict,
        reason=reason,
        source_type=SourceType.RESEARCH,
        source_id=fact.fact_id,
        url=fact.source_url,
        quote=fact.quote,
        quote_char_span=fact.quote_char_span,
        source_sha256=fact.source_sha256,
        model=model or RULES_MODEL,
        model_version=model_version or RULES_VERSION,
    )


def _bare(text: str, reason: str) -> Receipt:
    return Receipt(
        claim_text=text,
        verdict=Verdict.UNSUPPORTED,
        reason=reason,
        source_type=SourceType.NONE,
        source_id=None,
        url=None,
        quote=None,
        quote_char_span=None,
        source_sha256=None,
        model=RULES_MODEL,
        model_version=RULES_VERSION,
    )


def _retarget(receipt: Receipt, text: str) -> Receipt:
    if receipt.claim_text == text:
        return receipt
    return Receipt(
        claim_text=text,
        verdict=receipt.verdict,
        reason=receipt.reason,
        source_type=receipt.source_type,
        source_id=receipt.source_id,
        url=receipt.url,
        quote=receipt.quote,
        quote_char_span=receipt.quote_char_span,
        source_sha256=receipt.source_sha256,
        model=receipt.model,
        model_version=receipt.model_version,
    )
