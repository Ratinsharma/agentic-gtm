"""Fieldstone is fictional. The EU pack is a read-only copy of the cards."""

import ast
import importlib.util

import pytest
import yaml

from orchestrator.firewall import PackError, load_pack
from orchestrator.firewall.pack import repo_root
from orchestrator.objection_copilot.cards import APPROVED_CARDS

ROOT = repo_root()
FICTIONAL = "Fictional product for demonstration."
BANNED = (
    "intercom",
    "shopify",
    "stripe",
    "salesforce",
    "hubspot",
    "zendesk",
    "slack",
    "microsoft",
    "google",
    "amazon",
    "openai",
    "anthropic",
)


def _load_export():
    path = ROOT / "scripts" / "export_eu_pack.py"
    spec = importlib.util.spec_from_file_location("export_eu_pack", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_fieldstone_pack_is_fictional_and_loads():
    pack_path = ROOT / "packs" / "fieldstone-demo" / "pack.yaml"
    claims_path = ROOT / "packs" / "fieldstone-demo" / "claims.yaml"
    for path in (pack_path, claims_path):
        text = path.read_text(encoding="utf-8")
        assert FICTIONAL in text
        lowered = text.lower()
        for brand in BANNED:
            assert brand not in lowered
    pack = load_pack("fieldstone-demo")
    assert pack.name == "fieldstone-demo"
    assert pack.product == "Fieldstone"
    assert 15 <= len(pack.claims) <= 25
    assert pack.disclaimer
    assert FICTIONAL in pack.disclaimer


def test_eu_pack_matches_a_fresh_export_and_does_not_edit_cards(tmp_path):
    cards_path = ROOT / "orchestrator" / "objection_copilot" / "cards.py"
    before = cards_path.read_bytes()
    module = _load_export()
    dest = tmp_path / "eu-ai-act"
    module.export_eu_pack(dest)
    assert cards_path.read_bytes() == before
    committed = ROOT / "packs" / "eu-ai-act"
    for name in ("pack.yaml", "claims.yaml"):
        assert (dest / name).read_bytes() == (committed / name).read_bytes()
    combined = (committed / "pack.yaml").read_text(encoding="utf-8")
    combined += (committed / "claims.yaml").read_text(encoding="utf-8")
    assert FICTIONAL not in combined
    assert "Not legal advice." in combined

    pack = load_pack("eu-ai-act")
    expected = [claim for card in APPROVED_CARDS for claim in card.claims]
    assert [claim.text for claim in pack.claims] == expected
    raw = yaml.safe_load((committed / "claims.yaml").read_text(encoding="utf-8"))["claims"]
    for card in APPROVED_CARDS:
        for item in raw:
            if item["card_id"] == card.objection_id:
                assert item["counsel_status"] == card.counsel_status


def test_eu_single_sentence_claims_support_themselves():
    from orchestrator.firewall import evaluate_draft
    from orchestrator.firewall.extract import extract_draft

    pack = load_pack("eu-ai-act")
    for claim in pack.claims:
        sentences = extract_draft(claim.text, pack.lexicon())
        if len(sentences) != 1:
            continue
        decision = evaluate_draft(claim.text, pack)
        assert decision.status.value == "SHIPPABLE", claim.id


def test_pack_loader_rejects_bad_files(tmp_path):
    with pytest.raises(PackError):
        load_pack("..")
    with pytest.raises(PackError):
        load_pack("HasCaps")
    with pytest.raises(PackError):
        load_pack("missing-pack", root=tmp_path)

    base = tmp_path / "packs" / "tiny"
    base.mkdir(parents=True)
    (base / "pack.yaml").write_text(
        "name: tiny\nproduct: Tiny\nas_of: '2026-12-20'\ndisclaimer: Demo only.\n",
        encoding="utf-8",
    )
    (base / "claims.yaml").write_text(
        """
claims:
  - id: A
    text: Tiny costs US$10 per user per month.
    values:
      - kind: currency
        text: US$10 per user per month
        amount: 99
        currency: USD
        unit: per user per month
    entities: [Tiny]
    source_url: https://tiny.example/pricing
    as_of: '2026-12-20'
""",
        encoding="utf-8",
    )
    with pytest.raises(PackError, match="missing from values"):
        load_pack("tiny", root=tmp_path)

    (base / "claims.yaml").write_text(
        """
claims:
  - id: A
    text: Tiny retains logs for 10 days.
    values:
      - kind: duration
        text: '10'
        amount: 10
    entities: [Tiny]
    source_url: https://tiny.example/docs
    as_of: '2026-12-20'
""",
        encoding="utf-8",
    )
    with pytest.raises(PackError, match="must state unit"):
        load_pack("tiny", root=tmp_path)

    (base / "claims.yaml").write_text(
        """
claims:
  - id: A
    text: Tiny is ready.
    values:
      - kind: number
        text: '9'
        amount: 9
    entities: [Tiny]
    source_url: https://tiny.example/docs
    as_of: '2026-12-20'
""",
        encoding="utf-8",
    )
    with pytest.raises(PackError, match="not in the claim text"):
        load_pack("tiny", root=tmp_path)

    (base / "claims.yaml").write_text(
        """
claims:
  - id: A
    text: Tiny is ready.
    values: []
    entities: [Tiny]
    source_url: https://tiny.example/docs
    as_of: '2026-12-20'
  - id: A
    text: Tiny is ready.
    values: []
    entities: [Tiny]
    source_url: https://tiny.example/docs
    as_of: '2026-12-20'
""",
        encoding="utf-8",
    )
    with pytest.raises(PackError, match="unique"):
        load_pack("tiny", root=tmp_path)


def test_pack_rejects_bool_amounts_and_empty_disclaimer(tmp_path):
    base = tmp_path / "packs" / "tiny"
    base.mkdir(parents=True)
    (base / "pack.yaml").write_text(
        "name: tiny\nproduct: Tiny\nas_of: '2026-12-20'\ndisclaimer: '   '\n",
        encoding="utf-8",
    )
    (base / "claims.yaml").write_text(
        """
claims:
  - id: A
    text: Tiny is ready.
    values: []
    entities: []
    source_url: https://tiny.example/docs
    as_of: '2026-12-20'
""",
        encoding="utf-8",
    )
    with pytest.raises(PackError, match="disclaimer"):
        load_pack("tiny", root=tmp_path)

    (base / "pack.yaml").write_text(
        "name: tiny\nproduct: Tiny\nas_of: '2026-12-20'\ndisclaimer: Demo only.\n",
        encoding="utf-8",
    )
    (base / "claims.yaml").write_text(
        """
claims:
  - id: A
    text: Tiny has 2 seats.
    values:
      - kind: number
        text: '2'
        amount: true
    entities: []
    source_url: https://tiny.example/docs
    as_of: '2026-12-20'
""",
        encoding="utf-8",
    )
    with pytest.raises(PackError, match="amount"):
        load_pack("tiny", root=tmp_path)


def test_firewall_modules_do_not_import_network_libraries():
    banned = {"httpx", "requests", "socket", "urllib", "aiohttp", "asyncpg"}
    for path in (ROOT / "orchestrator" / "firewall").glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                names = {(node.module or "").split(".")[0]}
            else:
                continue
            assert names.isdisjoint(banned), path.name


def test_claim_firewall_doc_states_the_limits():
    text = (ROOT / "docs" / "CLAIM-FIREWALL.md").read_text(encoding="utf-8")
    for phrase in (
        "US$49",
        "US$99",
        "unlimited",
        "Phase 1b",
        "false block",
        "paraphrase",
        "Is the price",
        "Just circling back.",
    ):
        assert phrase in text
    schema = (ROOT / "docs" / "TRACE-SCHEMA.md").read_text(encoding="utf-8")
    assert "trace.schema.json" in schema
    assert (ROOT / "docs" / "trace.schema.json").is_file()


