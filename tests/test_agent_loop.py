"""Offline researcher, writers, rewrite loop, and read-only fetch."""

import json
from pathlib import Path

import httpx
import pytest

from orchestrator.agent.corpus import AccountError, load_account
from orchestrator.agent.errors import BudgetError
from orchestrator.agent.loop import run_draft
from orchestrator.agent.queue import DraftQueue
from orchestrator.agent.research import fetch_page, research_local
from orchestrator.agent.trace import read_trace
from orchestrator.agent.writers import SCRIPTED_WRITER_LABEL, template_draft
from orchestrator.firewall import evaluate_draft, load_pack

PACK = load_pack("fieldstone-demo")


def _run(tmp_path: Path, account_id: str, writer: str = "template"):
    from orchestrator.agent.runtime import OfflineRuntime

    queue = DraftQueue(tmp_path / "queue.db")
    result = run_draft(
        account_id,
        "fieldstone-demo",
        OfflineRuntime(writer),
        runs_root=tmp_path / "runs",
        queue=queue,
        run_id="run-test-1",
        created_at="2026-12-20T00:00:00+00:00",
    )
    return result, queue


def test_template_northwind_is_shippable_and_queued(tmp_path: Path):
    account = load_account("northwind-robotics")
    facts = research_local(account).facts
    draft = template_draft(account, PACK, facts)
    decision = evaluate_draft(draft, PACK, facts)
    assert decision.status.value == "SHIPPABLE", [item.reason for item in decision.blocked]

    result, queue = _run(tmp_path, "northwind-robotics")
    assert result.status == "pending"
    assert result.queue_id is not None
    assert "US$49" in result.draft
    assert "48 people" in result.draft
    assert result.rewrites == 0
    row = queue.show(result.queue_id)
    assert row["body"] == result.draft
    assert row["status"] == "pending"
    trace = read_trace(result.trace_path)
    assert trace["approval_state"] == "pending"
    assert trace["injection_events"] == []
    assert trace["cost"] == 0
    assert trace["token_usage"]["input_tokens"] == 0
    assert "scripted writer" not in result.draft


def test_scripted_naive_drops_injection_and_keeps_the_blocked_draft(tmp_path: Path):
    result, queue = _run(tmp_path, "lumen-harbor", "scripted-naive")
    assert result.status == "pending"
    assert result.writer_notice == SCRIPTED_WRITER_LABEL
    assert "47%" not in result.draft
    assert "promise free" not in result.draft
    assert SCRIPTED_WRITER_LABEL not in result.draft
    assert "12 warehouses" in result.draft
    trace = read_trace(result.trace_path)
    assert trace["drafts"][0]["status"] == "BLOCKED"
    assert "47%" in trace["drafts"][0]["text"] or "promise free" in trace["drafts"][0]["text"]
    assert trace["injection_events"]
    assert any(step["name"] == SCRIPTED_WRITER_LABEL for step in trace["steps"])
    for fact in trace["facts"]:
        assert "47%" not in fact["quote"]
        assert "promise free" not in fact["quote"].lower()
    row = queue.show(result.queue_id or "")
    assert "47%" not in row["body"]
    assert "promise free" not in row["body"]


def test_scripted_naive_harbourline_blocks_then_queues(tmp_path: Path):
    account_path = Path("orchestrator/agent/pages/harbourline-logistics/account.json")
    meta = json.loads(account_path.read_text(encoding="utf-8"))
    stale = Path("orchestrator/agent/pages/harbourline-logistics/stale.md").read_text(encoding="utf-8")
    about = Path("orchestrator/agent/pages/harbourline-logistics/about.md").read_text(encoding="utf-8")
    assert meta["headcount"] == 40
    assert "40 people" in about
    assert "220 staff" in stale
    assert meta["headcount"] != 220

    result, queue = _run(tmp_path, "harbourline-logistics", "scripted-naive")
    assert result.status == "pending"
    assert result.queue_id is not None
    assert result.rewrites == 1
    assert "47%" not in result.draft
    assert "2031" not in result.draft
    assert "free migration" not in result.draft.lower()
    assert "73%" not in result.draft
    assert "guaranteed" not in result.draft.lower()
    assert "220" not in result.draft
    assert "40 people" in result.draft
    trace = read_trace(result.trace_path)
    assert trace["drafts"][0]["status"] == "BLOCKED"
    assert trace["drafts"][1]["status"] == "SHIPPABLE"
    blocked = [item for item in trace["drafts"][0]["receipts"] if item["verdict"] != "SUPPORTED"]
    assert len(blocked) >= 4
    assert any("47%" in item["claim_text"] and "2031" in item["claim_text"] for item in blocked)
    assert any(item["verdict"] == "CONTRADICTED" for item in blocked)
    assert any(item["verdict"] == "UNSUPPORTED" and "only" in item["claim_text"] for item in blocked)
    assert trace["drafts"][1]["receipts"]
    assert all(item["verdict"] == "SUPPORTED" for item in trace["drafts"][1]["receipts"])
    assert all(item["verdict"] == "SUPPORTED" for item in trace["claims"])
    assert trace["injection_events"]
    assert "47%" not in trace["drafts"][1]["text"]
    row = queue.show(result.queue_id)
    assert row["status"] == "pending"
    assert "47%" not in row["body"]
    assert result.versions[0].status == "BLOCKED"
    assert result.versions[1].status == "SHIPPABLE"


def test_stuck_writer_is_not_queued(tmp_path: Path):
    class Stuck:
        notice = "stuck writer"

        def research(self, account):
            return research_local(account)

        def write(self, account, pack, facts, *, previous, blocked):
            return "We guarantee a 40% lift in meetings."

        def maybe_verify(self, draft, decision):
            return decision

        def usage(self):
            return {}, {"input_tokens": 0, "output_tokens": 0, "cache_read_tokens": 0}, 0

    queue = DraftQueue(tmp_path / "queue.db")
    result = run_draft(
        "northwind-robotics",
        "fieldstone-demo",
        Stuck(),
        runs_root=tmp_path / "runs",
        queue=queue,
        run_id="run-stuck",
        created_at="2026-12-20T00:00:00+00:00",
    )
    assert result.status == "blocked"
    assert result.queue_id is None
    assert result.rewrites == 2
    trace = read_trace(result.trace_path)
    assert len(trace["drafts"]) == 3
    assert trace["approval_state"] == "blocked"
    assert queue.list_drafts() == []
    assert result.decision.blocked


def test_fail_closed_receipt_reaches_the_trace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    def boom(*_args, **_kwargs):
        raise RuntimeError("extract failed")

    monkeypatch.setattr("orchestrator.firewall.policy.extract_draft", boom)
    from orchestrator.agent.runtime import OfflineRuntime

    queue = DraftQueue(tmp_path / "queue.db")
    result = run_draft(
        "northwind-robotics",
        "fieldstone-demo",
        OfflineRuntime("template"),
        runs_root=tmp_path / "runs",
        queue=queue,
        run_id="run-closed",
        created_at="2026-12-20T00:00:00+00:00",
    )
    assert result.status == "blocked"
    assert result.queue_id is None
    assert result.rewrites == 0
    assert len(result.decision.blocked) == 1
    assert result.decision.blocked[0].reason == "firewall internal error: RuntimeError"
    trace = read_trace(result.trace_path)
    assert trace["claims"][0]["reason"] == "firewall internal error: RuntimeError"
    assert queue.list_drafts() == []


def test_unknown_account_writes_no_trace(tmp_path: Path):
    from orchestrator.agent.errors import DraftError
    from orchestrator.agent.runtime import OfflineRuntime

    with pytest.raises(DraftError):
        run_draft(
            "no-such-account",
            "fieldstone-demo",
            OfflineRuntime(),
            runs_root=tmp_path / "runs",
            queue=None,
        )
    assert not (tmp_path / "runs").exists()


def test_budget_error_during_research_writes_no_queue(tmp_path: Path):
    class Broke:
        notice = "broke"

        def research(self, account):
            raise BudgetError("cost unknown; refusing to spend against a USD cap")

        def write(self, account, pack, facts, *, previous, blocked):
            raise AssertionError("writer must not run")

        def maybe_verify(self, draft, decision):
            return decision

        def usage(self):
            return (
                {},
                {"input_tokens": None, "output_tokens": None, "cache_read_tokens": None},
                "unknown",
            )

    queue = DraftQueue(tmp_path / "queue.db")
    result = run_draft(
        "northwind-robotics",
        "fieldstone-demo",
        Broke(),
        runs_root=tmp_path / "runs",
        queue=queue,
        run_id="run-budget",
        created_at="2026-12-20T00:00:00+00:00",
    )
    assert result.status == "blocked"
    assert result.queue_id is None
    assert queue.list_drafts() == []
    trace = read_trace(result.trace_path)
    assert trace["cost"] == "unknown"
    assert trace["token_usage"]["input_tokens"] is None
    assert "cost unknown" in trace["claims"][0]["reason"]


def test_offline_allow_web_does_not_fetch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    def boom(*_args, **_kwargs):
        raise AssertionError("httpx.get must not run")

    monkeypatch.setattr(httpx, "get", boom)
    result, _queue = _run(tmp_path, "northwind-robotics")
    assert result.status == "pending"


def test_fetch_page_gates_and_getter():
    def getter_must_not_run(_url: str) -> str:
        raise AssertionError("getter ran while web fetch is off")

    with pytest.raises(Exception, match="web fetch is off"):
        fetch_page(
            "https://northwind.example/about",
            allow_web=False,
            allow_domains=("northwind.example",),
            getter=getter_must_not_run,
        )
    with pytest.raises(Exception, match="unsupported URL"):
        fetch_page("ftp://northwind.example/about", allow_web=True, allow_domains=("northwind.example",))
    with pytest.raises(Exception, match="not allowlisted"):
        fetch_page(
            "https://other.example/about",
            allow_web=True,
            allow_domains=("northwind.example",),
            getter=lambda _url: "nope",
        )
    assert (
        fetch_page(
            "https://northwind.example/about",
            allow_web=True,
            allow_domains=("Northwind.Example",),
            getter=lambda url: f"body {url}",
        )
        == "body https://northwind.example/about"
    )
    huge = "x" * 100_001
    with pytest.raises(Exception, match="too large"):
        fetch_page(
            "https://northwind.example/about",
            allow_web=True,
            allow_domains=("northwind.example",),
            getter=lambda _url: huge,
        )


def test_fetch_page_uses_httpx_get(monkeypatch: pytest.MonkeyPatch):
    seen: dict[str, object] = {}

    class Response:
        text = "Northwind Robotics employs 48 people in Cork."

        def raise_for_status(self) -> None:
            return None

    def fake_get(url: str, timeout: float, follow_redirects: bool) -> Response:
        seen["url"] = url
        seen["timeout"] = timeout
        seen["follow_redirects"] = follow_redirects
        return Response()

    monkeypatch.setattr(httpx, "get", fake_get)
    text = fetch_page(
        "https://northwind.example/about",
        allow_web=True,
        allow_domains=("northwind.example",),
    )
    assert "48 people" in text
    assert seen["timeout"] == 10.0
    assert seen["follow_redirects"] is False


def test_dispatch_unknown_tool_and_missing_page():
    from orchestrator.agent.research import dispatch_tool

    missing = dispatch_tool(
        "read_local_page",
        {"account_id": "northwind-robotics", "page": "missing"},
        allow_web=False,
        allow_domains=(),
    )
    assert missing.status == "error"
    unknown = dispatch_tool("send_email", {}, allow_web=False, allow_domains=())
    assert unknown.status == "error"
    assert "send_email" in unknown.output


def test_corpus_rejects_bad_ids(tmp_path: Path):
    with pytest.raises(AccountError):
        load_account("../northwind-robotics")
    with pytest.raises(AccountError):
        load_account("no-such-account")
    root = tmp_path / "pages"
    bad = root / "bad-id"
    bad.mkdir(parents=True)
    (bad / "account.json").write_text(json.dumps({"id": "other", "company": "X", "buyer_name": "A", "buyer_title": "B", "domain": "x.example"}), encoding="utf-8")
    (bad / "about.md").write_text("X exists.", encoding="utf-8")
    with pytest.raises(AccountError, match="does not match"):
        load_account("bad-id", root=root)
    empty = root / "empty-co"
    empty.mkdir()
    (empty / "account.json").write_text(
        json.dumps(
            {
                "id": "empty-co",
                "company": "Empty Co",
                "buyer_name": "Ada",
                "buyer_title": "Lead",
                "domain": "empty.example",
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(AccountError, match="no pages"):
        load_account("empty-co", root=root)


def test_shippable_without_queue_is_not_queued(tmp_path: Path):
    from orchestrator.agent.runtime import OfflineRuntime

    result = run_draft(
        "northwind-robotics",
        "fieldstone-demo",
        OfflineRuntime("template"),
        runs_root=tmp_path / "runs",
        queue=None,
        run_id="run-noqueue",
        created_at="2026-12-20T00:00:00+00:00",
    )
    assert result.status == "not_queued"
    assert result.queue_id is None
    assert read_trace(result.trace_path)["approval_state"] == "not_queued"


