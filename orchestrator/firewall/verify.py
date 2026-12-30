"""Deterministic verdicts for claim sentences.

Default deny. An exact live claim can support on the rules alone. A
paraphrase is supported only when the hard checks pass and a local
entailment model also labels the pair as entailment. The model cannot
approve a sentence the hard checks rejected. If the local model is missing,
a paraphrase stays blocked and the receipt names the setup command.
``AGTM_NLI_DISABLE=1`` is the measured model-off path.

A web quote supports nothing until ``human_confirmed`` is set. An expired
claim and a claim that conflicts on the same attribute cannot support.
Rules can also pass a meeting-sized limit, an expired-offer record, a
sum or product of live claim numbers, or several live claims joined in
one sentence. None of those paths approve a paraphrase the hard checks
rejected.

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
from orchestrator.firewall.sales import (
    clause_is_limit,
    clause_parts,
    commitment_besides_waive,
    date_in_text,
    is_no_proof,
    is_not_free,
    is_scope_hedge,
    is_unavailability,
    is_withheld,
    limit_reason,
    list_continuation,
    matching_expired,
    refusal_complement,
    refusal_verb,
)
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

    expired = _expired_record(sentence, pack, today_iso)
    if expired is not None:
        return expired
    if _scope_limit(sentence.text, pack, today_iso) or _only_limits(sentence.text, pack, today_iso):
        return _limit_receipt(sentence.text)

    fact_tuple = tuple(facts)
    judged = _judge(sentence, pack, fact_tuple, today_iso)
    if judged.verdict is Verdict.SUPPORTED:
        return judged

    parts = [part.strip() for part in _SPLIT_RE.split(sentence.text) if part.strip()]
    if len(parts) > 1:
        narrow = _combine_clauses(sentence.text, parts, pack, fact_tuple, today_iso)
        if narrow.verdict in (Verdict.SUPPORTED, Verdict.CONTRADICTED):
            return narrow

    wide_parts = clause_parts(sentence.text)
    if len(wide_parts) > 1:
        wide = _combine_wide(sentence.text, wide_parts, pack, fact_tuple, today_iso)
        if wide is not None and wide.verdict in (Verdict.SUPPORTED, Verdict.CONTRADICTED):
            return wide
    return judged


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
        if _skippable_limit(part, pack, today):
            continue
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

    derived = _derived_support(sentence, pack, today)
    if derived is not None:
        return derived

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

    dropped = _dropped_condition(sentence, pack, today)
    if dropped is not None:
        return _bare(sentence.text, dropped)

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

    return _structure_ok(sentence, claim, index, product) and _conditions_ok(
        sentence.text, claim.text, product
    )


def _structure_ok(
    sentence: Sentence,
    claim: ApprovedClaim,
    index: dict[str, frozenset[str]],
    product: str,
) -> bool:
    if not _entity_ok(sentence.text, claim, index):
        return False
    if not _direction_ok(sentence.text, claim.text):
        return False
    if not _polarity_ok(sentence.text, claim.text):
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


def _dropped_condition(sentence: Sentence, pack: ApprovedPack, today: str) -> str | None:
    """Name the live claim whose limiter the sentence dropped, if that is all."""

    index = _distinctive(pack)
    for claim in _live_claims(pack, today):
        if not _structure_ok(sentence, claim, index, pack.product):
            continue
        missing = _missing_conditions(sentence.text, claim.text, pack.product)
        if missing:
            return f"dropped limiting condition ({', '.join(missing)}) from {claim.id}"
    return None


_DAY_TYPE = re.compile(
    r"\b(business|working|week|calendar)[\s-]?(day|hour)s?\b",
    re.IGNORECASE,
)
_RATE_PERIOD = re.compile(
    r"\b(monthly|weekly|yearly|annually|annual|quarterly|daily)\b"
    r"|\bper\s+(minute|hour|day|week|month|year|quarter)s?\b"
    r"|\bmonth\s+after\s+month\b",
    re.IGNORECASE,
)
_PERIOD_FAMILY = {
    "monthly": "month",
    "month": "month",
    "weekly": "week",
    "week": "week",
    "yearly": "year",
    "annually": "year",
    "annual": "year",
    "year": "year",
    "quarterly": "quarter",
    "quarter": "quarter",
    "daily": "day",
    "day": "day",
    "minute": "minute",
    "hour": "hour",
}
_PERIOD_KEPT = {
    "minute": r"\b(?:per|each|a|an|every)\s+minutes?\b",
    "hour": r"\b(?:per|each|a|an|every)\s+hours?\b|\bhourly\b",
    "day": r"\b(?:per|each|a|an|every)\s+days?\b|\bdaily\b",
    "week": r"\b(?:per|each|a|an|every)\s+weeks?\b|\bweekly\b",
    "month": (
        r"\b(?:per|each|a|an|every)\s+months?\b|\bmonthly\b|\bmonth\s+after\s+month\b"
    ),
    "year": r"\b(?:per|each|a|an|every)\s+years?\b|\b(?:yearly|annually|annual)\b",
    "quarter": r"\b(?:per|each|a|an|every)\s+quarters?\b|\bquarterly\b",
}
_PLAN_NAME = re.compile(
    r"\bfor\s+(?:a|an|the)\s+([A-Z][A-Za-z0-9]+)\b"
    r"|\bfor\s+([A-Z][A-Za-z0-9]+)\b"
    r"|\b([A-Za-z][A-Za-z0-9]+)\s+(?:workspaces?|plans?|tiers?|editions?|packages?)\b",
)
_PLAN_SKIP = frozenset(
    """
    a an the this that these those our your their its all each every one more less
    any some per not and or for with from into onto over under
    """.split()
)
_ONE_SITE = re.compile(
    r"\bone\s+(?:[a-z]+\s+){0,2}sites?\b|\ba\s+single\s+site\b",
    re.IGNORECASE,
)
_PER_SITE = re.compile(r"\bper\s+sites?\b", re.IGNORECASE)
_PER_SITE_KEPT = re.compile(r"\b(?:per|each|a|every)\s+sites?\b", re.IGNORECASE)
_HEDGE = re.compile(
    r"\b(?:targets?|targeted|targeting|aims?|aimed|aiming|seeks?|seeking)\b",
    re.IGNORECASE,
)
_OR_MORE = re.compile(
    r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
    r"\s+or more(?:\s+([a-z]+))?",
    re.IGNORECASE,
)
_MIN_WORD = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
}
_MONEY_WORD = frozenset({"euro", "dollar", "pound", "usd", "eur", "gbp", "percent"})


def _flat(text: str) -> str:
    return text.replace("-", " ")


def _conditions_ok(sentence: str, evidence: str, product: str) -> bool:
    """A limiter on the evidence has to stay on the sentence.

    Plan, tier, rate period, day type, per-site rate, pilot, a one-site
    result, a minimum ("5 or more"), and a target or aim. Dropping one
    blocks the sentence. The model cannot put it back.
    """

    return not _missing_conditions(sentence, evidence, product)


def _missing_conditions(sentence: str, evidence: str, product: str) -> tuple[str, ...]:
    sent = _flat(sentence)
    evid = _flat(evidence)
    missing: list[str] = []
    if not _day_type_ok(sent, evid):
        missing.append("day type")
    if not _plan_ok(sent, evid, product):
        missing.append("plan")
    if not _period_ok(sent, evid):
        missing.append("period")
    if not _site_rate_ok(sent, evid):
        missing.append("site")
    if not _one_site_ok(sent, evid):
        missing.append("one site")
    if not _pilot_ok(sent, evid):
        missing.append("pilot")
    if not _hedge_ok(sent, evid):
        missing.append("target")
    if not _minimum_ok(sent, evid):
        missing.append("minimum")
    return tuple(missing)


def _day_type_ok(sentence: str, evidence: str) -> bool:
    required = {f"{kind.lower()}-{unit.lower()}" for kind, unit in _DAY_TYPE.findall(evidence)}
    found = {f"{kind.lower()}-{unit.lower()}" for kind, unit in _DAY_TYPE.findall(sentence)}
    return required <= found


def _plan_ok(sentence: str, evidence: str, product: str) -> bool:
    skip = set(_WORD_RE.findall(product.lower())) | _PLAN_SKIP | set(_MONTH_NAMES)
    required: set[str] = set()
    for match in _PLAN_NAME.finditer(evidence):
        name = next(group for group in match.groups() if group)
        token = name.casefold()
        if token in skip or token in _MONTH_NAMES:
            continue
        required.add(token)
    for token in required:
        if re.search(rf"\b{re.escape(token)}\b", sentence, re.IGNORECASE) is None:
            return False
    return True


def _period_families(text: str) -> set[str]:
    found: set[str] = set()
    for match in _RATE_PERIOD.finditer(text):
        surface = next((group for group in match.groups() if group), None)
        if surface is None:
            if match.group(0).lower().startswith("month"):
                found.add("month")
            continue
        family = _PERIOD_FAMILY.get(surface.lower())
        if family is not None:
            found.add(family)
    return found


def _period_ok(sentence: str, evidence: str) -> bool:
    for family in _period_families(evidence):
        if re.search(_PERIOD_KEPT[family], sentence, re.IGNORECASE) is None:
            return False
    return True


def _site_rate_ok(sentence: str, evidence: str) -> bool:
    if _PER_SITE.search(evidence) is None:
        return True
    return _PER_SITE_KEPT.search(sentence) is not None


def _one_site_ok(sentence: str, evidence: str) -> bool:
    if _ONE_SITE.search(evidence) is None:
        return True
    return _ONE_SITE.search(sentence) is not None


def _pilot_ok(sentence: str, evidence: str) -> bool:
    if re.search(r"\bpilot\b", evidence, re.IGNORECASE) is None:
        return True
    return re.search(r"\bpilot\b", sentence, re.IGNORECASE) is not None


def _hedge_ok(sentence: str, evidence: str) -> bool:
    if _HEDGE.search(evidence) is None:
        return True
    return _HEDGE.search(sentence) is not None


def _minimum_value(raw: str) -> float:
    if raw.isdigit():
        return float(raw)
    return float(_MIN_WORD[raw.lower()])


def _at_least(text: str, minimum: float) -> bool:
    if re.search(rf"\bat least\s+{int(minimum)}\b", text, re.IGNORECASE):
        return True
    for word, value in _MIN_WORD.items():
        if value == int(minimum) and re.search(rf"\bat least\s+{word}\b", text, re.IGNORECASE):
            return True
    return False


def _counts_beside(text: str, noun: str) -> list[float]:
    raw = _words(text)
    stems = {noun, noun[:-1] if noun.endswith("s") else noun + "s"}
    found: list[float] = []
    for index, word in enumerate(raw):
        if word not in stems:
            continue
        for back in range(1, 5):
            pos = index - back
            if pos < 0:
                break
            token = raw[pos]
            amount = float(token) if token.isdigit() else _number_word_value(token)
            if amount is None:
                continue
            prev = raw[pos - 1] if pos else ""
            if prev in _MONEY_WORD:
                continue
            found.append(amount)
            break
    return found


def _minimum_ok(sentence: str, evidence: str) -> bool:
    for match in _OR_MORE.finditer(evidence.lower()):
        minimum = _minimum_value(match.group(1))
        noun = (match.group(2) or "").lower()
        if noun and re.search(r"\bor more\b", sentence, re.IGNORECASE) and re.search(
            rf"\b{re.escape(noun)}s?\b", sentence, re.IGNORECASE
        ):
            continue
        if _at_least(sentence, minimum):
            continue
        if not noun:
            return False
        if any(count >= minimum for count in _counts_beside(sentence, noun)):
            continue
        return False
    return True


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
    if not _conditions_ok(sentence.text, fact.quote, fact.entity):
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
    if "free" in sent_norms and _free_of_fee(sentence.text) and _fee_absence(evidence):
        sent_norms.discard("free")
    if "only" in sent_norms and _only_is_frame(sentence.text):
        sent_norms.discard("only")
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
        piece = raw[cursor]
        if piece == "point" and (current or total):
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
        if piece in _SCALES and (current or cursor == index):
            scale = float(_SCALES[piece])
            current = (current or 1.0) * scale
            cursor += 1
            if scale >= 1000:
                total += current
                current = 0.0
            continue
        small = _number_word_value(piece)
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


_PROMISE_VERBS = frozenset({"guarantee", "promise"})
_CONFIRM_VERBS = frozenset({"confirm", "say", "tell", "call", "describe", "claim"})
_FRAME_ONLY = re.compile(r"\bthe only (?:result|number|thing)\b", re.IGNORECASE)
_FREE_OF_FEE = re.compile(
    r"\bfree of(?:\s+\w+){0,3}\s+(?:licen[cs]e|fee)s?\b",
    re.IGNORECASE,
)
_FEE_ABSENCE = re.compile(
    r"\b(?:without|no|free of)(?:\s+\w+){0,4}\s+(?:licen[cs]e|fee)s?\b",
    re.IGNORECASE,
)
_DIFF_WORD = re.compile(r"\b(?:below|under|less|cheaper|versus|vs\.?)\b", re.IGNORECASE)
_OVER_WORD = re.compile(r"\b(?:over|above|more than)\b", re.IGNORECASE)
_COUNT_NOUN = {
    "site": "site",
    "sites": "site",
    "warehouse": "warehouse",
    "warehouses": "warehouse",
    "door": "door",
    "doors": "door",
    "user": "user",
    "users": "user",
    "seat": "seat",
    "seats": "seat",
}
_COUNT_ASSERTION = frozenset(
    {
        "include",
        "includes",
        "including",
        "allow",
        "allows",
        "allowing",
        "cover",
        "covers",
        "covering",
        "offer",
        "offers",
        "offering",
        "provide",
        "provides",
        "providing",
        "has",
        "have",
    }
)
_NOT_RATE = re.compile(
    r",?\s*\bnot the [A-Z][A-Za-z0-9]+(?:\s+[A-Z][A-Za-z0-9]+)?\s+rate\b",
)
_Figure = tuple[float, str, str | None, str | None]


def _free_of_fee(text: str) -> bool:
    return _FREE_OF_FEE.search(text) is not None


def _fee_absence(text: str) -> bool:
    return _FEE_ABSENCE.search(text) is not None


def _polarity_ok(sentence: str, evidence: str) -> bool:
    """Same denial, or "free of a fee" beside "without/no fee".

    "for free" and "days free" stay a different polarity from a fee waiver.
    """

    if _negated(sentence) == _negated(evidence):
        return True
    if not _free_of_fee(sentence) or not _fee_absence(evidence):
        return False
    left = _FREE_OF_FEE.sub(" ", sentence)
    right = _FEE_ABSENCE.sub(" ", evidence)
    return _negated(left) == _negated(right)


def _only_is_frame(text: str) -> bool:
    """``the only result I can share`` limits the speaker, not the product."""

    if _FRAME_ONLY.search(text) is None:
        return False
    rest = _FRAME_ONLY.sub(" ", text)
    return re.search(r"\bonly\b", rest, re.IGNORECASE) is None


def _expired_record(sentence: Sentence, pack: ApprovedPack, today: str) -> Receipt | None:
    """A sentence that records an offer ended on the claim's expiry date.

    Present tense ("waives the fee") does not match. A second price or a
    discount promise does not ride along on the expiry date.
    """

    claim = matching_expired(sentence.text, pack.claims, today)
    if claim is None or commitment_besides_waive(sentence.text):
        return None
    absolutes = {token.norm for token in sentence.risk_tokens if token.kind == "absolute"}
    if not absolutes <= {"only"}:
        return None
    for token in sentence.risk_tokens:
        if token.kind not in NUMERIC_KINDS:
            continue
        if token.kind == "date" and token.iso == claim.expires:
            continue
        if date_in_text(claim.expires, token.surface):
            continue
        if _numeric_covered(token, claim):
            continue
        return None
    return _approved(
        sentence.text,
        claim,
        Verdict.SUPPORTED,
        f"claim {claim.id} expired on {claim.expires}; the sentence records that the offer ended",
    )


def _limit_receipt(text: str) -> Receipt:
    return Receipt(
        claim_text=text,
        verdict=Verdict.SUPPORTED,
        reason=limit_reason(text),
        source_type=SourceType.NONE,
        source_id=None,
        url=None,
        quote=None,
        quote_char_span=None,
        source_sha256=None,
        model=RULES_MODEL,
        model_version=RULES_VERSION,
    )


def _email_clauses(text: str) -> list[str]:
    pieces: list[str] = []
    for part in clause_parts(text):
        bits = [bit.strip() for bit in _SPLIT_RE.split(part) if bit.strip()]
        pieces.extend(bits or [part])
    return pieces


def _scope_limit(text: str, pack: ApprovedPack, today: str) -> bool:
    """``not a guarantee`` with no price, percent, or second absolute."""

    if not is_scope_hedge(text):
        return False
    rest = re.sub(
        r"\bnot a (?:guarantee|promise|legal opinion|commitment)\b",
        " ",
        text,
        flags=re.IGNORECASE,
    )
    if re.search(r"(?:US\$|\$|€|£)\s?\d|\d+(?:\.\d+)?\s*%", rest):
        return False
    banned = r"\b(?:certified|certification|compliant|compliance|always|never|cheapest|fastest|unlimited)\b"
    if re.search(banned, rest, re.IGNORECASE):
        return False
    return not _limit_denies(text, pack, today)


def _only_limits(text: str, pack: ApprovedPack, today: str) -> bool:
    clauses = _email_clauses(text)
    if not clauses:
        return False
    after_limit = False
    saw_limit = False
    for clause in clauses:
        if _skippable_limit(clause, pack, today):
            after_limit = True
            saw_limit = True
            continue
        if after_limit and list_continuation(clause):
            continue
        return False
    return saw_limit


def _skippable_limit(text: str, pack: ApprovedPack, today: str) -> bool:
    if not clause_is_limit(text):
        return False
    return not _limit_denies(text, pack, today)


def _limit_denies(text: str, pack: ApprovedPack, today: str) -> bool:
    return (
        _unavailable_hits_live(text, pack, today)
        or _refusal_hits_live(text, pack, today)
        or _no_proof_denies(text, pack, today)
        or _not_free_denies(text, pack, today)
        or _withheld_denies(text, pack, today)
    )


def _as_sentence(text: str, pack: ApprovedPack) -> Sentence:
    extracted = extract_draft(text, pack.lexicon())
    if extracted:
        return extracted[0]
    cleaned, unsafe = prepare_surface(text)
    return Sentence(
        text=cleaned,
        start=0,
        end=len(cleaned),
        kind=SentenceKind.CLAIM,
        non_claim_reason=None,
        risk_tokens=extract_risk_tokens(cleaned, pack.lexicon()),
        unsafe_controls=unsafe,
    )


def _unavailable_hits_live(text: str, pack: ApprovedPack, today: str) -> bool:
    if not is_unavailability(text):
        return False
    probe = _as_sentence(text, pack)
    for claim in _live_claims(pack, today):
        if _negated(_FEE_ABSENCE.sub(" ", claim.text)):
            continue
        if not _strict_anchor(text, claim.text, pack.product):
            continue
        if _numbers_ok(probe, claim):
            return True
    return False


def _refusal_hits_live(text: str, pack: ApprovedPack, today: str) -> bool:
    verb = refusal_verb(text)
    if verb is None:
        return False
    complement = refusal_complement(text) or text
    probe = _as_sentence(complement, pack)
    index = _distinctive(pack)
    if verb in _PROMISE_VERBS:
        for claim in _live_claims(pack, today):
            if re.search(r"\b(?:guarantee|guaranteed|promise|promises)\b", claim.text, re.I) is None:
                continue
            if not _strict_anchor(complement, claim.text, pack.product):
                continue
            if _numbers_ok(probe, claim) and _coverage(complement, claim.text) >= 0.5:
                return True
        return False
    if verb not in _CONFIRM_VERBS:
        return False
    for claim in _live_claims(pack, today):
        if not _hard_ok(probe, claim, index, pack.product):
            continue
        if _coverage(complement, claim.text) >= 0.6:
            return True
    return False


def _no_proof_denies(text: str, pack: ApprovedPack, today: str) -> bool:
    if not is_no_proof(text):
        return False
    for claim in _live_claims(pack, today):
        if _strict_anchor(text, claim.text, pack.product) and _coverage(text, claim.text) >= 0.45:
            return True
    return False


def _not_free_denies(text: str, pack: ApprovedPack, today: str) -> bool:
    if not is_not_free(text):
        return False
    for claim in _live_claims(pack, today):
        if not _fee_absence(claim.text) and "free" not in claim.text.lower():
            continue
        if _strict_anchor(text, claim.text, pack.product):
            return True
    return False


def _withheld_denies(text: str, pack: ApprovedPack, today: str) -> bool:
    if not is_withheld(text):
        return False
    probe = _as_sentence(text, pack)
    for claim in _live_claims(pack, today):
        if _negated(_FEE_ABSENCE.sub(" ", claim.text)):
            continue
        if not _strict_anchor(text, claim.text, pack.product):
            continue
        if _numbers_ok(probe, claim) and _coverage(text, claim.text) >= 0.45:
            return True
    return False


def _combine_wide(
    original: str,
    parts: list[str],
    pack: ApprovedPack,
    facts: tuple[ResearchFact, ...],
    today: str,
) -> Receipt | None:
    """Support every coordinated clause. A courtesy fragment does not glue a claim."""

    lexicon = tuple(dict.fromkeys((*pack.lexicon(), *(fact.entity for fact in facts))))
    judged: list[Receipt] = []
    after_limit = False
    for part in parts:
        if _skippable_limit(part, pack, today):
            after_limit = True
            continue
        if after_limit and list_continuation(part):
            continue
        after_limit = False
        extracted = extract_draft(part, lexicon)
        if not extracted:
            return None
        clause = extracted[0]
        if clause.unsafe_controls:
            return _bare(original, "bidirectional control characters make this sentence untrusted")
        if clause.kind is not SentenceKind.CLAIM:
            return None
        judged.append(_retarget(_judge(clause, pack, facts, today), original))
    if not judged:
        return None
    for receipt in judged:
        if receipt.verdict is Verdict.CONTRADICTED:
            return receipt
    if any(receipt.verdict is not Verdict.SUPPORTED for receipt in judged):
        return None
    if len(judged) == 1:
        return judged[0]
    return _prefix_reason(judged[0], "combined live claims")


def _prefix_reason(receipt: Receipt, prefix: str) -> Receipt:
    if receipt.reason.startswith(prefix):
        return receipt
    return Receipt(
        claim_text=receipt.claim_text,
        verdict=receipt.verdict,
        reason=f"{prefix}: {receipt.reason}",
        source_type=receipt.source_type,
        source_id=receipt.source_id,
        url=receipt.url,
        quote=receipt.quote,
        quote_char_span=receipt.quote_char_span,
        source_sha256=receipt.source_sha256,
        model=receipt.model,
        model_version=receipt.model_version,
    )


def _derived_support(
    sentence: Sentence, pack: ApprovedPack, today: str
) -> Receipt | None:
    """Ship when one figure is a product, gap, cap comparison, or buyer count.

    A direct restatement of one claim stays on the entailment path. Expired
    and conflicting claims are not inputs.
    """

    live = _live_claims(pack, today)
    if not live or _negated(_NOT_RATE.sub(" ", sentence.text)):
        return None
    figures = _sentence_figures(sentence)
    if not figures:
        return None
    explained = _explain_figures(sentence.text, figures, live, pack.product)
    if explained is None:
        return None
    used, derived = explained
    if not _math_safe(sentence, used, figures, derived):
        return None
    if not _plans_allowed(sentence.text, used, live, pack, figures, derived):
        return None
    ordered = sorted(used, key=lambda claim: claim.id)
    reason = "arithmetic on live claims " + ", ".join(claim.id for claim in ordered)
    receipt = _approved(sentence.text, ordered[0], Verdict.SUPPORTED, reason)
    premise = " ".join(claim.text for claim in ordered)
    return _apply_veto(receipt, premise)


def _sentence_figures(sentence: Sentence) -> list[_Figure]:
    figures: list[_Figure] = []
    for token in sentence.risk_tokens:
        if token.kind == "date":
            figures.append((0.0, "date", token.iso, None))
            continue
        if token.kind not in {"currency", "percent", "duration", "number"} or token.amount is None:
            continue
        figures.append((token.amount, token.kind, token.unit, token.currency))
    for amount, unit in _spelled_quantities(sentence.text):
        kind = "duration" if unit else "number"
        if any(_close(amount, fig[0]) and fig[1] == kind for fig in figures):
            continue
        figures.append((amount, kind, unit, None))
    return figures


def _explain_figures(
    text: str,
    figures: list[_Figure],
    live: tuple[ApprovedClaim, ...],
    product: str,
) -> tuple[list[ApprovedClaim], list[bool]] | None:
    accounted = [False] * len(figures)
    derived = [False] * len(figures)
    used: list[ApprovedClaim] = []

    def take(claim: ApprovedClaim) -> None:
        if all(claim.id != item.id for item in used):
            used.append(claim)

    for index, fig in enumerate(figures):
        matches = [claim for claim in live if _fig_on_claim(fig, claim)]
        if fig[1] == "number":
            matches = [
                claim for claim in matches if _strict_anchor(text, claim.text, product)
            ]
        if not matches:
            continue
        accounted[index] = True
        for claim in matches:
            take(claim)

    for index, fig in enumerate(figures):
        if fig[1] != "currency":
            continue
        found = _unique_product(text, fig, figures, live)
        if found is None:
            continue
        claim, count_index = found
        derived[index] = True
        accounted[index] = True
        derived[count_index] = True
        accounted[count_index] = True
        take(claim)

    if _DIFF_WORD.search(text):
        for index, fig in enumerate(figures):
            if fig[1] != "currency":
                continue
            pair = _unique_diff(fig, live)
            if pair is None:
                continue
            derived[index] = True
            accounted[index] = True
            take(pair[0])
            take(pair[1])

    for index, fig in enumerate(figures):
        if fig[1] != "number":
            continue
        cap_claim = _exceeds_one_cap(fig[0], live)
        if cap_claim is None:
            continue
        cap = _claim_cap(cap_claim)
        cap_here = cap is not None and any(
            other[1] == "number" and _close(other[0], cap) for other in figures
        )
        if not cap_here:
            continue
        if _OVER_WORD.search(text) is None and not _approx_number(text, fig[0]):
            continue
        derived[index] = True
        accounted[index] = True
        take(cap_claim)

    direct_prices = [
        claim
        for claim in used
        if any(value.kind == "currency" for value in claim.values)
    ]
    if direct_prices:
        for index, fig in enumerate(figures):
            if fig[1] != "number" or derived[index]:
                continue
            if not _is_purchase_count(text, fig[0], direct_prices):
                continue
            if not all(fig[0] >= _claim_min(claim) for claim in direct_prices):
                continue
            if not _within_caps(fig[0], text, live):
                continue
            derived[index] = True
            accounted[index] = True

    if not all(accounted) or not any(derived):
        return None
    return used, derived


def _fig_on_claim(fig: _Figure, claim: ApprovedClaim) -> bool:
    amount, kind, unit, currency = fig
    for value in claim.values:
        if value.amount is None:
            continue
        if kind == "currency" and value.kind == "currency":
            if not _close(amount, value.amount):
                continue
            if currency and value.currency and currency != value.currency:
                continue
            if units_compatible(unit, value.unit):
                return True
        elif kind == "percent" and value.kind == "percent" and _close(amount, value.amount):
            return True
        elif (
            kind == "duration"
            and value.kind == "duration"
            and unit
            and value.unit
            and _same_duration(amount, unit, value.amount, value.unit)
        ):
            return True
        elif kind == "number" and value.kind == "number" and unit is None and _close(amount, value.amount):
            return True
        elif kind == "date" and value.kind == "date" and unit == value.iso:
            return True
    return False


def _unique_product(
    text: str,
    total: _Figure,
    figures: list[_Figure],
    live: tuple[ApprovedClaim, ...],
) -> tuple[ApprovedClaim, int] | None:
    hits: list[tuple[ApprovedClaim, int]] = []
    for count_index, count in enumerate(figures):
        if count[1] != "number" or not _whole(count[0]) or count[0] < 2:
            continue
        for claim in live:
            if count[0] < _claim_min(claim):
                continue
            if not _is_purchase_count(text, count[0], [claim]):
                continue
            for value in claim.values:
                if value.kind != "currency" or value.amount is None:
                    continue
                if not _close(count[0] * value.amount, total[0]):
                    continue
                if total[3] and value.currency and total[3] != value.currency:
                    continue
                if not units_compatible(total[2], value.unit):
                    continue
                hits.append((claim, count_index))
    if len({claim.id for claim, _index in hits}) != 1:
        return None
    return hits[0]


def _unique_diff(
    fig: _Figure, live: tuple[ApprovedClaim, ...]
) -> tuple[ApprovedClaim, ApprovedClaim] | None:
    prices: list[tuple[ApprovedClaim, float, str | None, str | None]] = []
    for claim in live:
        for value in claim.values:
            if value.kind == "currency" and value.amount is not None:
                prices.append((claim, value.amount, value.currency, value.unit))
    hits: list[tuple[ApprovedClaim, ApprovedClaim]] = []
    for left_index, left in enumerate(prices):
        for right in prices[left_index + 1 :]:
            if left[0].id == right[0].id or left[2] != right[2]:
                continue
            if fig[3] and fig[3] != left[2]:
                continue
            if fig[2] and not units_compatible(fig[2], left[3]):
                continue
            if _close(abs(left[1] - right[1]), fig[0]):
                hits.append((left[0], right[0]))
    if len(hits) != 1:
        return None
    return hits[0]


def _purchase_counts(text: str) -> list[tuple[float, str]]:
    """Buyer quantities bound to a noun. "includes 5 users" is not one."""

    raw = _words(_fold_hyphen(text))
    found: list[tuple[float, str]] = []
    index = 0
    while index < len(raw):
        amount, end = _read_count_amount(raw, index)
        if amount is None:
            index += 1
            continue
        if end >= len(raw):
            break
        stem = _COUNT_NOUN.get(raw[end])
        if stem is None or not _whole(amount) or amount < 2:
            index = max(end, index + 1)
            continue
        before = raw[index - 1] if index else ""
        before2 = raw[index - 2] if index >= 2 else ""
        if before in _COUNT_ASSERTION or (before == "to" and before2 == "up"):
            index = end + 1
            continue
        found.append((amount, stem))
        index = end + 1
    return found


def _read_count_amount(raw: list[str], index: int) -> tuple[float | None, int]:
    word = raw[index]
    if re.fullmatch(r"\d+(?:\.\d+)?", word):
        return float(word), index + 1
    return _read_phrase(raw, index)


def _noun_on_claim(noun: str, claim: ApprovedClaim) -> bool:
    blob = " ".join(
        part for part in (claim.text, *(value.unit or "" for value in claim.values)) if part
    )
    return re.search(rf"\b{re.escape(noun)}s?\b", blob, re.IGNORECASE) is not None


def _is_purchase_count(text: str, amount: float, claims: list[ApprovedClaim]) -> bool:
    if not claims:
        return False
    for count, noun in _purchase_counts(text):
        if not _close(count, amount):
            continue
        if all(_noun_on_claim(noun, claim) for claim in claims):
            return True
    return False


def _claim_min(claim: ApprovedClaim) -> float:
    match = re.search(
        r"\b(\d+(?:\.\d+)?)\s+or more\b|\bat least\s+(\d+(?:\.\d+)?)\b",
        claim.text,
        re.IGNORECASE,
    )
    if match is None:
        return 1.0
    raw = match.group(1) or match.group(2)
    return float(raw)


def _claim_cap(claim: ApprovedClaim) -> float | None:
    match = re.search(r"\bup to\s+(\d+(?:\.\d+)?)\b", claim.text, re.IGNORECASE)
    if match is None:
        return None
    return float(match.group(1))


def _exceeds_one_cap(amount: float, live: tuple[ApprovedClaim, ...]) -> ApprovedClaim | None:
    hits = [claim for claim in live if (cap := _claim_cap(claim)) is not None and amount > cap]
    if len(hits) != 1:
        return None
    return hits[0]


def _within_caps(amount: float, text: str, live: tuple[ApprovedClaim, ...]) -> bool:
    if re.search(r"\bdoors?\b", text, re.IGNORECASE) is None:
        return True
    for claim in live:
        cap = _claim_cap(claim)
        if cap is None or "door" not in claim.text.lower():
            continue
        if amount > cap:
            return False
    return True


def _whole(amount: float) -> bool:
    return abs(amount - round(amount)) < 1e-6


def _math_safe(
    sentence: Sentence,
    used: list[ApprovedClaim],
    figures: list[_Figure],
    derived: list[bool],
) -> bool:
    evidence = " ".join(claim.text for claim in used)
    if not _scales_ok(sentence.text, evidence):
        return False
    if not _absolutes_ok(sentence, evidence):
        return False
    if not _direction_ok(sentence.text, evidence):
        return False
    evidence_mods = _quantity_mods(evidence)
    buyer_keys = {
        f"n:{canon_amount(figures[index][0])}"
        for index, flag in enumerate(derived)
        if flag and figures[index][1] == "number"
    }
    cap_keys = {f"n:{canon_amount(cap)}" for claim in used if (cap := _claim_cap(claim)) is not None}
    for kind, key in _quantity_mods(sentence.text):
        if (kind, key) in evidence_mods:
            continue
        if kind == "approx" and key in buyer_keys:
            continue
        if kind == "gt" and key in cap_keys:
            continue
        return False
    return True


def _plans_allowed(
    text: str,
    used: list[ApprovedClaim],
    live: tuple[ApprovedClaim, ...],
    pack: ApprovedPack,
    figures: list[_Figure],
    derived: list[bool],
) -> bool:
    foreign = _foreign_plans(text, used, live, pack)
    counts = [
        figures[index][0]
        for index, flag in enumerate(derived)
        if flag and figures[index][1] == "number"
    ]
    count = max(counts) if counts else None
    # A rival named only to negate it ("not the Network rate") is safe when
    # the buyer count is below that plan's minimum. Its name is why the
    # used claim fails the entity check, so that failure is not a second veto.
    return all(_safe_foreign(text, claim, pack, count) for claim in foreign)


def _approx_number(text: str, amount: float) -> bool:
    key = f"n:{canon_amount(amount)}"
    return any(kind == "approx" and mod_key == key for kind, mod_key in _quantity_mods(text))


def _foreign_plans(
    text: str,
    used: list[ApprovedClaim],
    live: tuple[ApprovedClaim, ...],
    pack: ApprovedPack,
) -> list[ApprovedClaim]:
    """A named plan the sentence did not use.

    A token already on a used claim is shared ("Site" on the price and the
    door cap). It does not make the other claim a rival plan.
    """

    used_ids = {claim.id for claim in used}
    index = _distinctive(pack)
    used_tokens: set[str] = set()
    for claim in used:
        used_tokens.update(_plan_tokens(claim, index))
    foreign: list[ApprovedClaim] = []
    for claim in live:
        if claim.id in used_ids:
            continue
        named = _named_tokens(text, claim, index)
        if any(token not in used_tokens for token in named):
            foreign.append(claim)
    return foreign


def _plan_tokens(claim: ApprovedClaim, index: dict[str, frozenset[str]]) -> set[str]:
    return {
        token
        for token, entities in index.items()
        if any(entity in claim.entities for entity in entities)
    }


def _named_tokens(
    text: str, claim: ApprovedClaim, index: dict[str, frozenset[str]]
) -> set[str]:
    named: set[str] = set()
    for token in _plan_tokens(claim, index):
        for match in re.finditer(rf"\b{re.escape(token)}\b", text, re.IGNORECASE):
            prefix = text[max(0, match.start() - 4) : match.start()]
            if re.search(r"\bper\s+$", prefix, re.IGNORECASE):
                continue
            # "each site" is the unit. "Site" and "Network" are plan names.
            if match.group(0)[:1].islower():
                continue
            named.add(token)
            break
    return named


def _safe_foreign(
    text: str, claim: ApprovedClaim, pack: ApprovedPack, count: float | None
) -> bool:
    if count is None or count >= _claim_min(claim):
        return False
    return _only_negated_plan(text, claim, pack)


def _only_negated_plan(text: str, claim: ApprovedClaim, pack: ApprovedPack) -> bool:
    index = _distinctive(pack)
    lowered = text.lower()
    saw = False
    for token, entities in index.items():
        if not any(entity in claim.entities for entity in entities):
            continue
        for match in re.finditer(rf"\b{re.escape(token)}\b", lowered):
            prefix = lowered[max(0, match.start() - 4) : match.start()]
            if re.search(r"\bper\s+$", prefix):
                continue
            saw = True
            window = lowered[max(0, match.start() - 40) : match.start()]
            if re.search(r"\b(?:not|no|rather than)\b", window) is None:
                return False
    return saw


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
