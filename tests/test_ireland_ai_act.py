"""Tests for orchestrator.ireland_ai_act (PROVISIONAL Ireland EU AI Act tracker).

These tests pin the *epistemic status* of the tracker: the roster is a
provisional list of real Irish public bodies, never a set of verified AI Act
designations. A test must not assert ``status == "designated"`` — that would
make a legal fact out of a research assumption.
"""
from orchestrator.ireland_ai_act import (
    ROSTER_NOTICE,
    ROSTER_STATUS,
    UNVERIFIED_NOTICE,
    CompetentAuthority,
    IrelandAIActTracker,
)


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
    # Dates are as-of dated and cite a source; never presented as current fact.
    assert dates["source"].startswith("EUR-Lex 32024R1689")
    assert "re-verify" in dates["note"].lower()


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
    policy = t.get_policy_owners()
    assert all(ca.role == "MSA" for ca in msas)
    assert all(ca.role == "FRA" for ca in fras)
    assert all(ca.role == "policy" for ca in policy)
    # Every roster entry is accounted for in exactly one role bucket.
    assert len(msas) + len(fras) + len(policy) == len(IrelandAIActTracker.AUTHORITIES)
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
    assert ca.status == ROSTER_STATUS == "provisional"
    assert ca.status != "designated"
    assert ca.designation_status == UNVERIFIED_NOTICE
    assert "not verified" in ca.basis


def test_roster_is_marked_provisional_everywhere():
    assert IrelandAIActTracker.ROSTER_STATUS == "provisional"
    assert "PROVISIONAL" in ROSTER_NOTICE
    assert "no entry is verified" in ROSTER_NOTICE.lower()
    # No entry may claim to be a designated authority.
    for ca in IrelandAIActTracker.AUTHORITIES:
        assert ca.status == "provisional", ca.name
        assert ca.designation_status == UNVERIFIED_NOTICE, ca.name


def test_roster_contains_only_verifiable_bodies():
    """No invented Irish bodies may reappear in the roster.

    Names previously present in this file that could not be verified as Irish
    public bodies ("Road Transport Authority", "Tourism Regulatory Authority")
    must stay out.
    """
    removed = {"Road Transport Authority", "Tourism Regulatory Authority"}
    present = {ca.name for ca in IrelandAIActTracker.AUTHORITIES}
    assert not (removed & present)
    # A department is a policy owner, not a market surveillance authority.
    assert all(ca.role == "policy" for ca in IrelandAIActTracker.AUTHORITIES
               if ca.name.startswith("Department of"))


def test_roster_warnings_travel_with_the_roster():
    warnings = IrelandAIActTracker().roster_warnings()
    assert warnings
    joined = " ".join(warnings).lower()
    assert "provisional" in joined
    assert "not a legal fact" in joined
    assert "unverified" in joined


def test_checklist_items_are_questions_not_duties():
    t = IrelandAIActTracker()
    cl = t.get_compliance_checklist()
    assert cl["header"] == UNVERIFIED_NOTICE
    assert cl["ireland_specific"][0].startswith("Verify the current Irish Art 70")
    joined = " ".join(cl["high_risk_systems"]).lower()
    assert "question for counsel" in joined
