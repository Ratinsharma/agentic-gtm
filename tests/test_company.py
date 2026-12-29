"""Own-company import proposes claims and approves them one at a time."""

from pathlib import Path

import pytest
import yaml

from orchestrator.cli import main
from orchestrator.company import CompanyError, approve_one, import_docs, init_company
from orchestrator.firewall import load_pack

TODAY = "2026-12-29"
DOC = "Acme Starter costs US$10 per user per month.\nAcme keeps logs for 90 days.\nThanks\n"


def _workspace(tmp_path: Path) -> tuple[Path, Path]:
    doc = tmp_path / "notes.md"
    doc.write_text(DOC, encoding="utf-8")
    return tmp_path / "company", doc


def test_import_proposes_and_does_not_approve(tmp_path: Path):
    workspace, doc = _workspace(tmp_path)
    init_company(workspace, "acme", "Acme", today=TODAY)
    added = import_docs(workspace, "acme", [doc])
    assert [item["id"] for item in added] == ["ACME-001", "ACME-002"]
    claims = yaml.safe_load((workspace / "packs" / "acme" / "claims.yaml").read_text(encoding="utf-8"))
    assert claims["claims"] == []
    with pytest.raises(Exception, match="non-empty"):
        load_pack("acme", root=workspace)


def test_approve_one_leaves_the_other_proposed(tmp_path: Path):
    workspace, doc = _workspace(tmp_path)
    init_company(workspace, "acme", "Acme", today=TODAY)
    import_docs(workspace, "acme", [doc])
    approve_one(
        workspace,
        "acme",
        "ACME-001",
        owner="Ada",
        expires="2027-12-29",
        source_url="file:notes.md",
        today=TODAY,
    )
    pack = load_pack("acme", root=workspace)
    assert [claim.id for claim in pack.claims] == ["ACME-001"]
    assert pack.claims[0].text.startswith("Acme Starter costs")
    proposals = yaml.safe_load(
        (workspace / "packs" / "acme" / "proposed.yaml").read_text(encoding="utf-8")
    )["proposals"]
    by_id = {item["id"]: item["status"] for item in proposals}
    assert by_id == {"ACME-001": "approved", "ACME-002": "proposed"}
    again = import_docs(workspace, "acme", [doc])
    assert again == []


def test_approve_rejects_a_past_date_and_a_bad_url(tmp_path: Path):
    workspace, doc = _workspace(tmp_path)
    init_company(workspace, "acme", "Acme", today=TODAY)
    import_docs(workspace, "acme", [doc])
    with pytest.raises(CompanyError):
        approve_one(
            workspace,
            "acme",
            "ACME-001",
            owner="Ada",
            expires="2020-01-01",
            source_url="https://example.test/price",
            today=TODAY,
        )
    with pytest.raises(CompanyError):
        approve_one(
            workspace,
            "acme",
            "ACME-001",
            owner="Ada",
            expires="2027-12-29",
            source_url="javascript:alert(1)",
            today=TODAY,
        )
    claims = yaml.safe_load((workspace / "packs" / "acme" / "claims.yaml").read_text(encoding="utf-8"))
    assert claims["claims"] == []


def test_import_refuses_a_missing_file(tmp_path: Path):
    workspace, _doc = _workspace(tmp_path)
    init_company(workspace, "acme", "Acme", today=TODAY)
    with pytest.raises(CompanyError):
        import_docs(workspace, "acme", [tmp_path / "missing.md"])


def test_cli_init_import_approve(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    workspace, doc = _workspace(tmp_path)
    with pytest.raises(SystemExit) as exc:
        main(["init", "--workspace", str(workspace), "--name", "acme", "--product", "Acme"])
    assert exc.value.code == 0
    with pytest.raises(SystemExit) as exc:
        main(
            [
                "import",
                "--workspace",
                str(workspace),
                "--name",
                "acme",
                "--from",
                str(doc),
            ]
        )
    assert exc.value.code == 0
    assert "ACME-001" in capsys.readouterr().out
    with pytest.raises(SystemExit) as exc:
        main(
            [
                "approve",
                "--workspace",
                str(workspace),
                "--name",
                "acme",
                "--id",
                "ACME-001",
                "--owner",
                "Ada",
                "--expires",
                "2027-12-29",
                "--source-url",
                "https://example.test/price",
            ]
        )
    assert exc.value.code == 0
    assert load_pack("acme", root=workspace).claims[0].id == "ACME-001"
