"""Seven simulated days. Quiet days print nothing. Every item has proof."""

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from orchestrator.gtm.morning import RULES, MorningError, run_morning

URL = "https://example.com/harbourline"
BASE = "Harbourline ships freight."
CHANGED = "Harbourline ships freight.\nFieldstone Starter is listed at US$49.\n"
CLAIM = {
    "id": "FS-1",
    "owner": "ada",
    "expires": "2026-03-19",
    "text": "Fieldstone Starter costs US$49 per user per month.",
    "account": "harbourline",
    "source_url": "https://example.com/pricing",
}
FOLLOW = {
    "account": "harbourline",
    "due_on": "2026-03-07",
    "note": "Maya asked for a pricing note on 2026-02-20.",
}


def _extras(text: str) -> list[dict[str, str]]:
    return [
        {"url": f"https://example.com/p/{i}", "text": text.format(i=i), "account": f"acct-{i}"}
        for i in range(12)
    ]


def _pages(main: str, extra: str) -> list[dict[str, str]]:
    return [{"url": URL, "text": main, "account": "harbourline"}, *_extras(extra)]


def _proof(item: dict[str, object]) -> None:
    assert item["why_now"]
    assert item["proof_url"]
    assert item["proof_date"]
    assert item["proof_hash"]
    assert str(item["proof_quote"]).strip()
    assert item["action"]
    assert "20" in str(item["why_now"]) or "20" in str(item["proof_date"])


def test_rules_are_visible():
    assert "freshness" in RULES
    assert "at most 10" in RULES


def test_seven_days_keep_proof_and_stay_quiet(tmp_path: Path):
    book = tmp_path / "book.json"
    quiet = {1, 2, 4, 6}
    seen: dict[int, list[dict[str, object]]] = {}
    for number in range(1, 8):
        today = f"2026-03-0{number}"
        if number < 3:
            pages = _pages(BASE, "Account note {i}.")
        elif number < 7:
            pages = _pages(CHANGED, "Account note {i}.")
        else:
            pages = _pages(CHANGED, "Account note {i}.\nUpdate item for the file.\n")
        seen[number] = run_morning(
            book,
            today=today,
            pages=pages,
            product="Fieldstone",
            claims=[CLAIM],
            followups=[FOLLOW],
        )
    for number in quiet:
        assert seen[number] == []
    assert len(seen[3]) == 1
    assert seen[3][0]["kind"] == "page"
    assert "US$49" in str(seen[3][0]["proof_quote"])
    assert len(seen[5]) == 1
    assert seen[5][0]["kind"] == "claim"
    assert len(seen[7]) == 10
    assert any(item["kind"] == "followup" for item in seen[7])
    for day_items in seen.values():
        for item in day_items:
            _proof(item)


def test_private_url_writes_nothing(tmp_path: Path):
    book = tmp_path / "book.json"
    missing = tmp_path / "no-such-page.txt"
    try:
        run_morning(
            book,
            today="2026-03-01",
            pages=[{"url": "http://127.0.0.1/secret", "path": str(missing), "account": "x"}],
        )
        raised = False
    except MorningError:
        raised = True
    assert raised
    assert not book.exists()
    assert not missing.exists()
    for url in (
        "http://10.1.1.1/a",
        "http://169.254.169.254/",
        "file:///C:/Windows/win.ini",
        "http://localhost/a",
    ):
        with pytest.raises(MorningError):
            run_morning(book, today="2026-03-01", pages=[{"url": url, "text": "x", "account": "x"}])
        assert not book.exists()


def test_whitespace_and_suppression_stay_quiet(tmp_path: Path):
    book = tmp_path / "book.json"
    page = [{"url": URL, "text": "Harbourline ships freight.", "account": "harbourline"}]
    assert run_morning(book, today="2026-03-01", pages=page, product="Fieldstone") == []
    padded = [{"url": URL, "text": "Harbourline ships freight. \n", "account": "harbourline"}]
    assert run_morning(book, today="2026-03-02", pages=padded, product="Fieldstone") == []
    changed = [{"url": URL, "text": "Harbourline ships freight.\nNew line.\n", "account": "harbourline"}]
    assert run_morning(
        book, today="2026-03-03", pages=changed, product="Fieldstone", suppressed={"harbourline"}
    ) == []


def test_stale_draft_has_proof(tmp_path: Path):
    items = run_morning(
        tmp_path / "book.json",
        today="2026-03-10",
        drafts=[
            {
                "id": "d1",
                "account": "harbourline",
                "waiting_since": "2026-03-01",
                "state": "awaiting_human",
                "body": "Hello Maya,\n\nFieldstone Starter costs US$49 per user per month.\n",
            }
        ],
    )
    assert len(items) == 1
    _proof(items[0])
    assert items[0]["action"] == "review the draft"


def test_store_claims_surface_once(tmp_path: Path):
    from orchestrator.gtm import RunStore

    store = RunStore(tmp_path / "gtm.db")
    store.start("harbourline-logistics", "fieldstone-demo", today="2026-12-29")
    state = "queued"
    for _ in range(6):
        state = store.advance(store.start("harbourline-logistics", "fieldstone-demo"))
        if state in {"awaiting_human", "blocked", "failed"}:
            break
    drafts, claims = RunStore(tmp_path / "gtm.db").queue_facts()
    assert claims
    book = tmp_path / "book.json"
    day = date(2027, 12, 10)
    shown: list[dict[str, object]] = []
    for _ in range(5):
        batch = run_morning(book, today=day.isoformat(), claims=claims, drafts=drafts)
        if not batch:
            break
        assert len(batch) <= 10
        shown.extend(batch)
        day += timedelta(days=1)
    assert shown
    for item in shown:
        _proof(item)
    assert run_morning(book, today=day.isoformat(), claims=claims, drafts=drafts) == []


def test_cli_morning_prints_json(tmp_path: Path, capsys):
    from orchestrator.cli import main

    pages = tmp_path / "pages.json"
    pages.write_text(
        json.dumps([{"url": URL, "text": BASE, "account": "harbourline"}]),
        encoding="utf-8",
    )
    book = tmp_path / "book.json"
    with pytest.raises(SystemExit) as first:
        main(
            [
                "morning",
                "--book",
                str(book),
                "--today",
                "2026-03-01",
                "--pages",
                str(pages),
                "--product",
                "Fieldstone",
            ]
        )
    assert first.value.code == 0
    pages.write_text(
        json.dumps([{"url": URL, "text": CHANGED, "account": "harbourline"}]),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as exc:
        main(
            [
                "morning",
                "--book",
                str(book),
                "--today",
                "2026-03-02",
                "--pages",
                str(pages),
                "--product",
                "Fieldstone",
            ]
        )
    assert exc.value.code == 0
    line = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    _proof(line)
