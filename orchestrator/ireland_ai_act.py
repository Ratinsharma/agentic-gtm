"""Ireland EU AI Act enforcement tracker — PROVISIONAL DATA ONLY.

Nothing in this module is a verified legal fact. In particular:

* ``AUTHORITIES`` is a **provisional research roster** of real Irish public
  bodies whose sectors may be relevant. No entry is verified as an AI Act
  designated market surveillance authority (Art 70) or fundamental rights body.
  Earlier revisions of this file listed names that could not be verified as
  Irish bodies at all; those have been removed rather than guessed at.
* ``CompetentAuthority.status`` is ``"provisional"`` for every entry. It is not
  ``"designated"`` and must never be presented as a designation fact.
* ``KEY_DATES`` are as-of dated against EUR-Lex 32024R1689 as amended by
  32026R1744 and need re-verification before any customer-facing use.
"""
from dataclasses import dataclass

ROSTER_STATUS = "provisional"
ROSTER_NOTICE = (
    "PROVISIONAL ROSTER — existing Irish public bodies listed by sector as a "
    "research starting point. No entry is verified as an AI Act designated "
    "market surveillance authority or fundamental rights body under Art 70. "
    "Counsel must confirm the current designation instrument before use."
)

UNVERIFIED_NOTICE = (
    "UNVERIFIED — not a legal determination and not a source-backed claim. "
    "Requires qualified counsel review."
)


@dataclass
class CompetentAuthority:
    """An Irish public body that MAY hold an EU AI Act role. Unverified.

    ``role`` records the role this tracker *assumes for research purposes*; it is
    not a confirmed designation. Use ``"policy"`` for a ministry or government
    department, which is not itself a market surveillance authority.
    """
    name: str
    sector: str
    role: str  # "MSA", "FRA", or "policy" — assumed, never confirmed
    status: str = ROSTER_STATUS
    designation_status: str = UNVERIFIED_NOTICE
    basis: str = "existing Irish public body; AI Act designation not verified"


class IrelandAIActTracker:
    """Provisional tracker for EU AI Act enforcement infrastructure in Ireland."""

    ROSTER_STATUS = ROSTER_STATUS
    ROSTER_NOTICE = ROSTER_NOTICE

    # Provisional research roster of real Irish public bodies, by sector. This is
    # NOT a fixed roster, NOT exhaustive, and NOT confirmed as the set of Irish
    # designated authorities. Art 70 designation in Ireland is a matter for the
    # Irish government and must be verified against the published instrument.
    AUTHORITIES = [
        CompetentAuthority("Central Bank of Ireland", "Financial Services", "MSA"),
        CompetentAuthority("Coimisiun na Mean", "Media and Broadcasting", "MSA"),
        CompetentAuthority(
            "Commission for Communications Regulation", "Telecommunications", "MSA"
        ),
        CompetentAuthority("Health and Safety Authority", "Workplace Safety", "MSA"),
        CompetentAuthority(
            "Health Products Regulatory Authority", "Medical Devices", "MSA"
        ),
        CompetentAuthority("Health Services Executive", "Healthcare", "MSA"),
        CompetentAuthority(
            "Irish Human Rights and Equality Commission", "Equality and Human Rights", "FRA"
        ),
        CompetentAuthority("National Disability Authority", "Disability Rights", "FRA"),
        CompetentAuthority("Ombudsman for Children", "Children's Rights", "FRA"),
        CompetentAuthority("Data Protection Commission", "Data Protection", "MSA"),
        CompetentAuthority("Environmental Protection Agency", "Environment", "MSA"),
        CompetentAuthority("Revenue Commissioners", "Tax and Customs", "MSA"),
        CompetentAuthority("National Transport Authority", "Transport", "MSA"),
        CompetentAuthority("Irish Aviation Authority", "Aviation", "MSA"),
        CompetentAuthority(
            "Department of Enterprise, Trade and Employment", "Enterprise", "policy"
        ),
    ]

    KEY_DATES = {
        "as_of": "2026-09-22",
        "prohibited_practices": "2025-02-02",
        "gpai": "2025-08-02",
        "transparency_obligations": "2026-08-02",
        "annex_iii_high_risk": "2027-12-02",
        "annex_i": "2028-08-02",
        "full_enforcement": "2028-08-02",
        "source": "EUR-Lex 32024R1689 as amended by 32026R1744",
        "note": "As-of dated; re-verify before any customer-facing use",
    }

    def __init__(self):
        self.authorities = {ca.name: ca for ca in self.AUTHORITIES}

    def get_by_sector(self, sector: str) -> list[CompetentAuthority]:
        """Get provisional roster entries by sector (case-insensitive)."""
        return [ca for ca in self.authorities.values() if sector.lower() in ca.sector.lower()]

    def get_market_surveillance_authorities(self) -> list[CompetentAuthority]:
        """Roster entries ASSUMED to be market surveillance authorities.

        Unverified — see ``ROSTER_NOTICE``.
        """
        return [ca for ca in self.authorities.values() if ca.role == "MSA"]

    def get_fundamental_rights_authorities(self) -> list[CompetentAuthority]:
        """Roster entries ASSUMED to be fundamental rights bodies. Unverified."""
        return [ca for ca in self.authorities.values() if ca.role == "FRA"]

    def get_policy_owners(self) -> list[CompetentAuthority]:
        """Government departments in the roster — not market surveillance authorities."""
        return [ca for ca in self.authorities.values() if ca.role == "policy"]

    def roster_warnings(self) -> list[str]:
        """Standing caveats that must travel with any use of this roster."""
        return [
            ROSTER_NOTICE,
            "Role values ('MSA' / 'FRA' / 'policy') are research assumptions, "
            "not designations.",
            "The roster is not exhaustive and the count is not a legal fact.",
            UNVERIFIED_NOTICE,
        ]

    def get_compliance_checklist(self) -> dict:
        """Preparation checklist for an Ireland AI Act review.

        Items are questions to take to counsel, not a compliance programme and
        not a statement that any duty applies to a given system.
        """
        return {
            "header": UNVERIFIED_NOTICE,
            "high_risk_systems": [
                "Question for counsel: is a conformity assessment required here?",
                "Question for counsel: what risk-management system (Art 9) is expected?",
                "Question for counsel: what technical documentation (Art 11) is expected?",
                "Question for counsel: which human-oversight measures (Art 14) apply?",
                "Question for counsel: is EU database registration (Art 49) required?",
            ],
            "transparency_obligations": [
                "Question for counsel: does an Art 50 duty apply to this channel, and who owes it?",
                "Art 50 transparency obligations are listed as applying from 2026-08-02 "
                "in this tracker's as-of dated data; confirm currency",
                "Question for counsel: is machine-readable marking required for generated content?",
            ],
            "provider_obligations": [
                "Question for counsel: is an authorised representative (Art 22) required?",
                "Question for counsel: what quality-management system (Art 17) is expected?",
                "Question for counsel: which serious-incident reporting duty applies?",
                "Question for counsel: what post-market monitoring is expected?",
            ],
            "ireland_specific": [
                "Verify the current Irish Art 70 designation instrument with counsel "
                "before naming any authority as competent",
                "Question for counsel: does the national AI regulatory sandbox (Art 57) apply?",
                "Monitor sector-specific guidance",
            ],
        }
