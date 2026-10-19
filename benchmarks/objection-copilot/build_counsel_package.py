"""Build a counsel review package without approving anything.

The package is a review bundle, not a decision. It compiles the exact card
claims a lawyer must approve, the disputed excerpt record, the open counsel
questions, and the claim register into one directory, with digests of every
input so counsel can see what was reviewed. It never changes
``counsel_status``; only a recorded decision in
``legal/COUNSEL-DECISION-LOG.md`` can do that.

By default the output must be outside the repository (a temp directory or a
counsel-controlled location). Generated review bundles are working papers, not
committed evidence.

    python benchmarks/objection-copilot/build_counsel_package.py --output /tmp/counsel-review
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from orchestrator.evals.manifest import sha256_file  # noqa: E402
from orchestrator.objection_copilot.cards import (  # noqa: E402
    APPROVED_CARDS,
    AS_OF,
    CARDS_REVIEWED,
    KNOWLEDGE_VERSION,
)
from orchestrator.objection_copilot.counsel import (  # noqa: E402
    parse_counsel_log as parse_counsel_log_shared,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_COUNSEL_LOG = REPO_ROOT / "legal" / "COUNSEL-DECISION-LOG.md"
DEFAULT_EXCERPTS = REPO_ROOT / "legal" / "ai-act-excerpts.json"
DEFAULT_CLAIM_REGISTER = REPO_ROOT / "playbooks" / "CLAIM-REGISTER.md"


def _clean_cell(value: str) -> str:
    text = value.strip()
    if text.startswith("`") and text.endswith("`") and len(text) >= 2:
        text = text[1:-1]
    return text.strip()


def parse_counsel_log(path: str | Path) -> list[dict[str, str]]:
    """Parse the counsel decision tables into structured rows.

    Delegates to `orchestrator.objection_copilot.counsel` so the bundle and the
    approval gate read the log through one implementation. Two parsers meant
    the gate could pass on rows this bundle never saw.
    """
    return parse_counsel_log_shared(path)


def _card_record(card: Any) -> dict[str, Any]:
    return {
        "objection_id": card.objection_id,
        "category": card.category,
        "title": card.title,
        "claims": list(card.claims),
        "spoken": card.spoken,
        "written": card.written,
        "discovery_question": card.discovery_question,
        "next_step": card.next_step,
        "counsel_status": card.counsel_status,
        "sources": [
            {
                "reference_id": source.reference_id,
                "instrument": source.instrument,
                "locator": source.locator,
                "url": source.url,
                "verification": source.verification,
                "verification_note": source.verification_note,
                "counsel_status": source.counsel_status,
            }
            for source in card.sources
        ],
    }


def build_counsel_package(
    output_dir: str | Path,
    *,
    counsel_log: str | Path = DEFAULT_COUNSEL_LOG,
    excerpts: str | Path = DEFAULT_EXCERPTS,
    claim_register: str | Path | None = DEFAULT_CLAIM_REGISTER,
    allow_repo_output: bool = False,
) -> dict[str, Any]:
    """Write the review bundle and return its input manifest."""
    output = Path(output_dir).resolve()
    if REPO_ROOT in output.parents and not allow_repo_output:
        raise PermissionError(
            "counsel review bundles are working papers: write them outside the "
            f"repository (tried {output})"
        )
    output.mkdir(parents=True, exist_ok=False)

    counsel_rows = parse_counsel_log(counsel_log)
    excerpts_payload = json.loads(Path(excerpts).read_text(encoding="utf-8"))
    cards_payload = [_card_record(card) for card in APPROVED_CARDS]
    claim_register_path = Path(claim_register) if claim_register is not None else None

    inputs: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "knowledge_version": KNOWLEDGE_VERSION,
        "cards_reviewed": CARDS_REVIEWED,
        "regulatory_as_of": AS_OF,
        "cards": {
            "count": len(cards_payload),
            "counsel_status": sorted({card["counsel_status"] for card in cards_payload}),
        },
        "counsel_log": {
            "path": str(Path(counsel_log)),
            "sha256": sha256_file(Path(counsel_log)),
            "open_rows": sum(1 for row in counsel_rows if row.get("section") == "open"),
            "decided_rows": sum(1 for row in counsel_rows if row.get("section") == "decided"),
        },
        "excerpts": {
            "path": str(Path(excerpts)),
            "sha256": sha256_file(Path(excerpts)),
            "status": excerpts_payload.get("_about", {}).get("status", ""),
            "counsel_gate": excerpts_payload.get("_about", {}).get("counsel_gate", ""),
        },
        "claim_register": (
            {
                "path": str(claim_register_path),
                "sha256": sha256_file(claim_register_path),
            }
            if claim_register_path is not None
            else None
        ),
    }
    (output / "README.md").write_text(
        "# Counsel review bundle — DRAFT, NOT APPROVED\n\n"
        "> This bundle is working papers for qualified counsel. It approves nothing. "
        "No card, claim, source, playbook, notice, or term in this directory may be "
        "quoted, published, or relied on until counsel records a decision in "
        "`legal/COUNSEL-DECISION-LOG.md`.\n\n"
        "## Contents\n\n"
        "- `cards.json`: the exact claims and source pins submitted for review.\n"
        "- `excerpts.json`: the transcribed, counsel-unverified excerpt record.\n"
        "- `counsel_decisions.json`: every open and decided counsel row.\n"
        "- `claim_register.md`: the claim register as supplied.\n"
        "- `inputs.json`: paths, digests, versions, and generation time.\n\n"
        "## How approval happens\n\n"
        "Counsel completes Decision, Decided by, and Date rows in the decision log. "
        "Only then may `counsel_status` change, and only for the scope counsel names.\n",
        encoding="utf-8",
        newline="\n",
    )
    (output / "cards.json").write_text(
        json.dumps(cards_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (output / "excerpts.json").write_text(
        json.dumps(excerpts_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (output / "counsel_decisions.json").write_text(
        json.dumps(counsel_rows, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    if claim_register_path is not None:
        (output / "claim_register.md").write_bytes(claim_register_path.read_bytes())
    (output / "inputs.json").write_text(
        json.dumps(inputs, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return inputs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--counsel-log", type=Path, default=DEFAULT_COUNSEL_LOG)
    parser.add_argument("--excerpts", type=Path, default=DEFAULT_EXCERPTS)
    parser.add_argument("--claim-register", type=Path, default=DEFAULT_CLAIM_REGISTER)
    parser.add_argument(
        "--allow-repo-output",
        action="store_true",
        help="permit writing inside the repository (tests only)",
    )
    args = parser.parse_args()
    inputs = build_counsel_package(
        args.output,
        counsel_log=args.counsel_log,
        excerpts=args.excerpts,
        claim_register=args.claim_register,
        allow_repo_output=args.allow_repo_output,
    )
    print(json.dumps(inputs, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
