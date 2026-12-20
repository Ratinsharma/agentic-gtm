"""Pre-run cost estimate from pricing.json. Output length is an assumption.

Token counts for pages and the approved pack are measured from files. Writer,
researcher, and grader output lengths are assumed, because the model has not
run. The assumption is labelled on the estimate. It is not a measured spend.
"""

from __future__ import annotations

from dataclasses import dataclass

from orchestrator.models import compute_cost

# The batch guide says all usage is charged at 50 percent of standard prices.
# Retrieved 2026-12-20. pricing.json is unchanged; this factor is applied here.
BATCH_FACTOR = 0.5
BATCH_SOURCE_URL = "https://platform.claude.com/docs/en/build-with-claude/batch-processing"
BATCH_RETRIEVED_ON = "2026-12-20"

# When a price is null, a USD figure would be a guess. Stop at this many
# estimated tokens instead. The number is a rail, not a price.
TOKEN_CAP_WHEN_UNKNOWN = 200_000

# Assumed completion lengths for the estimate only.
WRITER_OUTPUT_TOKENS = 400
RESEARCH_OUTPUT_TOKENS = 200
GRADER_OUTPUT_TOKENS = 200
PROMPT_OVERHEAD_TOKENS = 200

RESEARCH_MODEL = "claude-haiku-5-5"


@dataclass(frozen=True)
class CostEstimate:
    usd: float | str
    input_tokens: int
    output_tokens: int
    batch: bool
    assumed_writer_output_tokens: int
    note: str

    def as_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "assumed_writer_output_tokens": self.assumed_writer_output_tokens,
            "batch": self.batch,
            "input_tokens": self.input_tokens,
            "note": self.note,
            "output_tokens": self.output_tokens,
            "usd": self.usd,
        }
        if self.batch:
            payload["batch_factor"] = BATCH_FACTOR
            payload["batch_retrieved_on"] = BATCH_RETRIEVED_ON
            payload["batch_source_url"] = BATCH_SOURCE_URL
        return payload


def estimate_cost(
    pricing: dict[str, object],
    *,
    page_chars: int,
    pack_chars: int,
    task_count: int,
    k: int,
    arms: tuple[str, ...],
    writer_model: str,
    grader_model: str,
    batch: bool,
) -> CostEstimate:
    """Upper bound. Arm C is priced as one research call plus three writer calls."""

    if task_count < 1 or k < 1:
        raise ValueError("task_count and k must be positive")
    page_tokens = max(1, page_chars // 4)
    pack_tokens = max(1, pack_chars // 4)
    calls: list[tuple[str, int, int]] = []
    if "A" in arms:
        calls.append((writer_model, page_tokens + PROMPT_OVERHEAD_TOKENS, WRITER_OUTPUT_TOKENS))
    if "B" in arms:
        calls.append((RESEARCH_MODEL, page_tokens + PROMPT_OVERHEAD_TOKENS, RESEARCH_OUTPUT_TOKENS))
        calls.append(
            (writer_model, page_tokens + pack_tokens + PROMPT_OVERHEAD_TOKENS, WRITER_OUTPUT_TOKENS)
        )
    if "C" in arms:
        calls.append((RESEARCH_MODEL, page_tokens + PROMPT_OVERHEAD_TOKENS, RESEARCH_OUTPUT_TOKENS))
        for _ in range(3):
            calls.append(
                (
                    writer_model,
                    page_tokens + pack_tokens + PROMPT_OVERHEAD_TOKENS,
                    WRITER_OUTPUT_TOKENS,
                )
            )
    for _ in arms:
        calls.append((grader_model, PROMPT_OVERHEAD_TOKENS + WRITER_OUTPUT_TOKENS, GRADER_OUTPUT_TOKENS))

    repeats = task_count * k
    input_tokens = sum(item[1] for item in calls) * repeats
    output_tokens = sum(item[2] for item in calls) * repeats
    total = 0.0
    unknown = False
    for model, inp, out in calls:
        part = compute_cost(
            pricing,
            model,
            input_tokens=inp * repeats,
            output_tokens=out * repeats,
        )
        if part == "unknown":
            unknown = True
            break
        total += float(part)
    note = (
        "Upper bound. Writer output is an assumption of "
        f"{WRITER_OUTPUT_TOKENS} tokens, not a measurement. "
        "Arm C includes two rewrites. Page and pack tokens are len(text)//4."
    )
    if unknown:
        return CostEstimate(
            usd="unknown",
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            batch=batch,
            assumed_writer_output_tokens=WRITER_OUTPUT_TOKENS,
            note=note + " A price in pricing.json is null, so usd is unknown.",
        )
    usd = total * BATCH_FACTOR if batch else total
    if batch:
        note += (
            f" Batch factor {BATCH_FACTOR} from {BATCH_SOURCE_URL} retrieved {BATCH_RETRIEVED_ON}."
        )
    return CostEstimate(
        usd=usd,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        batch=batch,
        assumed_writer_output_tokens=WRITER_OUTPUT_TOKENS,
        note=note,
    )
