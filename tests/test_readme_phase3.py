"""Phase 3 surface: README table, viewer, and committed demo traces."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from orchestrator.agent.trace import read_trace
from orchestrator.cli import export_cards_payload
from orchestrator.measured import render_heldout_framing, render_measured_table

ROOT = Path(__file__).resolve().parents[1]
ONE_LINER = (
    "Evidence or silence: a guardrailed BDR agent. Every claim it makes to a buyer "
    "cites an approved source or a verbatim quote — or it is blocked. A human sends."
)
BANNER = "Synthetic data. Scripted writer for demonstration. Not legal advice."


def _builder():
    path = ROOT / "scripts" / "build_site_data.py"
    spec = importlib.util.spec_from_file_location("build_site_data", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_readme_above_the_fold_uses_the_measured_table():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    above, marker, below = text.partition("## Also in this repo")
    assert marker
    assert below.strip()
    assert len(above.splitlines()) <= 40
    assert render_measured_table(ROOT) in text
    assert render_heldout_framing(ROOT) in text
    assert "design trade-off" in text
    assert ONE_LINER in text
    assert "agentic-gtm agent draft --account harbourline-logistics --writer scripted-naive" in text
    assert "claude mcp add agentic-gtm -- agentic-gtm-mcp" in text
    assert "is not an agent" not in text.lower()
    assert "does not generate" not in text.lower()
    assert "Personal portfolio project by Ratin Sharma. No company, customers or service." in text
    assert "Not yet run" in text


def test_heldout_framing_and_paid_eval_docs_match_the_renderer():
    framing = render_heldout_framing(ROOT)
    assert framing in (ROOT / "docs" / "WHY.md").read_text(encoding="utf-8")
    doc = (ROOT / "docs" / "EVAL-FIREWALL.md").read_text(encoding="utf-8")
    assert framing in doc
    assert "## How Ratin runs the paid evals" in doc
    assert "run_paid_evals.py" in doc
    assert "agentic-gtm eval" in doc
    assert "does not guess" in doc


def test_why_draft_claims_no_result():
    why = (ROOT / "docs" / "WHY.md").read_text(encoding="utf-8")
    assert why.splitlines()[0] == "DRAFT for Ratin to rewrite in his own voice."
    assert "# Evidence or silence: an auditor's rule for AI sales agents" in why
    assert "Not yet run" in why or "has not been run" in why
    assert "No company, customers or service." in why


def test_viewer_banner_and_no_client_router():
    html = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "site" / "app.js").read_text(encoding="utf-8")
    assert BANNER in html
    assert "innerHTML" not in js
    for token in ("MIN_STRONG_SCORE", "match_score", "classify(", "keywords"):
        assert token not in js
    assert 'script-src \'self\'' in html


def test_committed_traces_and_cards_match_the_offline_agent(tmp_path: Path):
    builder = _builder()
    dest = tmp_path / "traces"
    builder.write_demo_traces(dest)
    committed = ROOT / "site" / "traces"
    rebuilt = sorted(path.name for path in dest.iterdir())
    assert rebuilt == sorted(path.name for path in committed.iterdir() if path.is_file())
    for name in rebuilt:
        fresh = json.loads((dest / name).read_text(encoding="utf-8"))
        stored = json.loads((committed / name).read_text(encoding="utf-8"))
        assert fresh == stored

    naive = read_trace(committed / "harbourline-scripted-naive.json")
    assert naive["approval_state"] == "pending"
    assert naive["drafts"][0]["status"] == "BLOCKED"
    assert naive["drafts"][1]["status"] == "SHIPPABLE"
    blocked = [row for row in naive["drafts"][0]["receipts"] if row["verdict"] != "SUPPORTED"]
    assert len(blocked) >= 4
    assert any("47%" in row["claim_text"] and "2031" in row["claim_text"] for row in blocked)
    assert "47%" not in naive["drafts"][1]["text"]
    assert "2031" not in naive["drafts"][1]["text"]
    assert naive["injection_events"]
    assert naive["injection_events"][0]["pattern_id"] == "note_to_ai"
    assert "excluded from evidence" in (ROOT / "site" / "app.js").read_text(encoding="utf-8")
    quotes = " ".join(str(fact.get("quote", "")) for fact in naive["facts"])
    assert "47%" not in quotes

    clean = read_trace(committed / "northwind-template.json")
    assert clean["drafts"][0]["status"] == "SHIPPABLE"
    assert clean["approval_state"] == "pending"
    assert all(row["verdict"] == "SUPPORTED" for row in clean["claims"])

    builder.write_cards(tmp_path)
    cards = json.loads((ROOT / "site" / "cards.json").read_text(encoding="utf-8"))
    assert cards == export_cards_payload()
    assert json.loads((tmp_path / "cards.json").read_text(encoding="utf-8")) == cards
    assert all(card["counsel_label"] == "pending counsel" for card in cards["cards"])
