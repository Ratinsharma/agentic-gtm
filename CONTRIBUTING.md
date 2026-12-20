# Contributing to Agentic GTM

This repo is a personal portfolio project by a working account executive. Contributions are welcome but the quality bar is high.

## Before you start

Two rules decide most of what gets merged:

1. **Do not add a model call to the Objection Copilot path.** The Copilot is
   card-backed and deterministic on purpose. A generative path is a separate surface
   with a separate gate, not a refactor of this one. See
   [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md#7-deliberate-non-goals).
2. **Do not make a legal claim without a pinpoint and a date.** If you touch
   [`orchestrator/objection_copilot/cards.py`](orchestrator/objection_copilot/cards.py),
   add or update the row in
   [`playbooks/CLAIM-REGISTER.md`](playbooks/CLAIM-REGISTER.md) and, if counsel has
   reviewed it, the `CD-###` reference in
   [`legal/COUNSEL-DECISION-LOG.md`](legal/COUNSEL-DECISION-LOG.md). A locator you have
   not confirmed against the consolidated text is `unverified` — say so rather than
   guessing a paragraph number.

## What We Accept

1. **New playbooks** — Must include: real scenario, agent architecture, prompts, and measurable outcome (or expected outcome if new). Structure must follow the playbook template in [playbooks/_TEMPLATE.md](playbooks/_TEMPLATE.md) (canonical structure for all files under `playbooks/`).
2. **New workflow patterns** — Must be runnable or reproducible with clear setup instructions.
3. **Research swarm improvements** — Better prompts, new scout sources, improved evaluation criteria.
4. **Benchmarks** — Must include methodology, raw data, and reproducible setup.
5. **Diagrams & architectures** — Must be clear, accurate, and use Mermaid or exported images.
6. **Objection Copilot improvements** — A card rewrite that makes a draft more usable, a
   real quality check, a deterministic routing rule, or a keyboard/UI fix. Routing
   changes must keep the clarify path intact: a tie or a weak match has to return
   `needs_human_review`, never a first-match.

## What We Don't Accept

- Framework tutorials (those belong in framework docs, not here)
- Theoretical "what if" content without runnable code
- Pure link dumps
- Playbooks that don't follow the [playbooks/_TEMPLATE.md](playbooks/_TEMPLATE.md) structure (missing scenario, architecture, prompts, or outcome sections)
- Anything without a GTM or commercial translation
- A `confidence` field, a percentage on a match score, or any other presentation of an
  uncalibrated ranking signal as a probability
- Synthesised citation identifiers. Source ids are derived from the instrument and the
  provision (`EU-2024-1689-ART-6-ANNEX-III`); a fabricated `EURLEX-<id>` is a defect,
  not a shortcut.

## How to Contribute

1. Fork the repo
2. Create a branch: `git checkout -b feature/your-feature-name`
3. Make your changes following the structure above
4. Run the checks (below) — all of them
5. Submit a PR with:
   - What you added
   - Why it's better than existing alternatives
   - How you tested it
6. Reviews: playbook changes (new or edited files under `playbooks/`) require **two approvals** before merge — a **content reviewer** (structure against [playbooks/_TEMPLATE.md](playbooks/_TEMPLATE.md), prompts, style guide) and a **domain reviewer** (GTM/regulatory accuracy — e.g. GDPR or EU AI Act claims). Both must sign off independently; one approval is not sufficient for playbook changes. **Enforcement note:** .github/CODEOWNERS can require only the *first* reviewer. The second approval is a branch-protection setting, so the rule is only real once the repository owner has configured a second required reviewer in Settings -> Branches. Until then this is a convention, not a control. Other contributions need one approval. Reviews typically turn around within a few business days.

## Checks

Run all of these before opening a PR:

```bash
pytest                                    # full suite
mypy orchestrator                         # the CI type gate
ruff check .                              # full lint (CI blocks on a narrower set)
node --check web/app.js                   # UI syntax
python .github/scripts/check_links.py     # relative Markdown links, no network
pip install build && python -m build --wheel   # must ship web/, orchestrator/evals/*.json and legal/*.json
# or: uv venv && uv pip install -e ".[dev]" && uv run python -m build --wheel
```

If you changed the UI, `tests/test_keyboard_ui.py` needs `node` on `PATH`; the
behavioural layer skips cleanly without it. New shortcuts must be added to the help
dialog in `web/index.html` **and** covered by a test — the suite asserts that the
advertised list and the implemented handlers agree.

## Style Guide

- Markdown for all docs
- Mermaid for diagrams (inline in MD)
- Python for any runnable code (with requirements.txt)
- All prompts in fenced code blocks
- Metrics/outcomes in tables
- No emojis except flag/country markers in playbook titles (and where already established)
- Terminology consistency: use **"multi-agent swarm"** for the agent patterns in this repo — don't alternate with "agent team", "AI agents system", etc.
- MEDDPICC is always all caps (never "Meddpicc" or "MEDDPICC" mixed case)
- Spoken card copy: 25–40 words, at most two claims. Written card copy: 90–220 words.
  Both are enforced at runtime and measured in `tests/test_objection_content.py`.

## Questions?

Open an issue or reach out on [LinkedIn](https://linkedin.com/in/ratin-sharma-ae).

