"""export-cards prints card text and does not include the router lexicon."""

import json

import pytest

from orchestrator.cli import export_cards_payload, main
from orchestrator.objection_copilot.service import LEGAL_NOTICE


def test_export_cards_json_is_pending_and_has_no_keywords(capsys: pytest.CaptureFixture[str]):
    with pytest.raises(SystemExit) as exc:
        main(["export-cards", "--json"])
    assert exc.value.code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload == export_cards_payload()
    assert payload["legal_notice"] == LEGAL_NOTICE
    assert len(payload["cards"]) == 15
    for card in payload["cards"]:
        assert card["counsel_status"] == "pending"
        assert card["counsel_label"] == "pending counsel"
        assert card["spoken"]
        assert card["written"]
        for key in ("keywords", "persona_keywords", "context_keywords", "roles"):
            assert key not in card
