"""Tests for orchestrator.ireland_ai_act (Ireland EU AI Act tracker)."""
from orchestrator.ireland_ai_act import CompetentAuthority, IrelandAIActTracker


def test_tracker_builds_authority_index():
    t = IrelandAIActTracker()
    assert len(t.authorities) == len(IrelandAIActTracker.AUTHORITIES)
    assert "Central Bank of Ireland" in t.authorities


def test_key_dates_covers_all_act_milestones():
    dates = IrelandAIActTracker.KEY_DATES
    for key in (
        "as_of",
        "prohibited_practices",
        "gpai",
        "transparency_obligations",
        "annex_iii_high_risk",
        "annex_i",
        "full_enforcement",
    ):
        assert key in dates
    assert dates["annex_iii_high_risk"] == "2027-12-02"


def test_get_by_sector_case_insensitive():
    t = IrelandAIActTracker()
    fs = t.get_by_sector("financial")
    assert any("Central Bank" in ca.name for ca in fs)
    none = t.get_by_sector("astronautics")
    assert none == []


def test_role_split_msa_vs_fra():
    t = IrelandAIActTracker()
    msas = t.get_market_surveillance_authorities()
    fras = t.get_fundamental_rights_authorities()
    assert all(ca.role == "MSA" for ca in msas)
    assert all(ca.role == "FRA" for ca in fras)
    assert len(msas) + len(fras) == len(IrelandAIActTracker.AUTHORITIES)
    assert len(fras) >= 3


def test_compliance_checklist_structure():
    t = IrelandAIActTracker()
    cl = t.get_compliance_checklist()
    for section in (
        "high_risk_systems",
        "transparency_obligations",
        "provider_obligations",
        "ireland_specific",
    ):
        assert section in cl
        assert isinstance(cl[section], list)
        assert cl[section]
    assert any("2026" in item for item in cl["transparency_obligations"])


def test_competent_authority_defaults():
    ca = CompetentAuthority(name="X", sector="Y", role="MSA")
    assert ca.status == "designated"
