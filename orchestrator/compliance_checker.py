"""EU AI Act compliance *indicators* for Ireland — NON-AUTHORITATIVE.

This module produces drafting aids for a qualified EU/Irish counsel review. It
is not legal advice, it is not a conformity assessment, and it never returns a
compliant / non-compliant verdict. Every output carries ``legal_notice``,
``as_of``, ``counsel_status``, ``sources`` and ``requires_counsel_review``.

Deliberate limitations:

* ``AISystem.risk_category`` is a **caller-declared input**. This module never
  classifies a system; classification under Art 6 and Annex I/III is a legal
  determination.
* Fields that would invite an unverified legal conclusion are not modelled.
  ``training_compute_flops`` and ``is_open_source`` were removed: the GPAI
  systemic-risk threshold (Art 55(1)) and the open-source carve-outs
  (Art 53(2)) depend on facts and on the consolidated text as amended, so they
  are carried as UNVERIFIED questions for counsel instead of as booleans.
* The Art 99 figures are the **published ceilings per tier**, not an assessed or
  expected penalty. Which tier applies, whether Art 99(6) adjustments or the
  undertaking/SME caps are engaged, and whether any fine is imposed at all are
  UNVERIFIED and reserved to counsel and the competent authority.
"""
import json
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

AS_OF = "2026-09-22"

LEGAL_NOTICE = (
    "NON-AUTHORITATIVE DRAFTING AID — not legal advice, not a conformity "
    "assessment, and not a compliance determination. No qualified counsel has "
    "reviewed this output. Every field is conditional on caller-supplied facts "
    "that have not been verified. Do not rely on it for a customer-facing, "
    "regulatory, or contractual statement."
)

COUNSEL_STATUS = "not_reviewed — no qualified counsel has reviewed this output"

REQUIRES_COUNSEL_REVIEW = True

SOURCES = (
    "Regulation (EU) 2024/1689 (EU AI Act), consolidated text, as amended by "
    "Regulation (EU) 2026/1744",
    "EUR-Lex CELEX 32024R1689 (article numbering in ARTICLE_MAP below)",
    "Regulation (EU) 2026/1744 (amendment affecting phased applicability dates)",
    "Ireland: competent-authority designation is provisional in this module and "
    "is NOT verified against any Irish government designation instrument",
)

AI_ACT_DATES = {
    "as_of": AS_OF,
    "prohibited_practices": "2025-02-02",
    "gpai": "2025-08-02",
    "annex_iii_high_risk": "2027-12-02",
    "annex_i": "2028-08-02",
    "art50": "2026-08-02",
}

# Concept -> article number (EU AI Act, consolidated text as amended by
# Regulation (EU) 2026/1744).
#
# Every value the Regulation's structure or dates are disputed in this repository
# is read from `legal/ai-act-excerpts.json`, which is a single dated file marked
# TRANSCRIBED, NOT VERIFIED BY COUNSEL. Hard-coding those values here is what
# let a wrong attribution sit behind a `verified` flag and a green test, so the
# mapping below is now derived and the disputes travel with the numbers.
#
# Counsel gate: legal/COUNSEL-DECISION-LOG.md CD-010..CD-017. Until those rows
# record a decision, nothing derived from this map may be stated to a customer
# as settled law.
_AI_ACT_EXCERPTS_PATH = (
    Path(__file__).resolve().parents[1] / "legal" / "ai-act-excerpts.json"
)
_AI_ACT_EXCERPTS: dict = json.loads(_AI_ACT_EXCERPTS_PATH.read_text(encoding="utf-8"))
_GPAI = _AI_ACT_EXCERPTS["gpai_articles"]
_ART99 = _AI_ACT_EXCERPTS["article_99_paragraphs"]

#: Statements that were previously asserted as fact and are now recorded as open
#: questions. Exposed so the readiness report and tests can assert that no code
#: path quietly reinstates them.
WITHDRAWN_LEGAL_STATEMENTS: tuple[str, ...] = (
    "Article 51 carries the obligations for providers of GPAI models "
    "(withdrawn: Art 51 is the classification article; obligations are Art 53)",
    "Article 52 carries the transparency obligations for providers of GPAI models "
    "(withdrawn: Art 52 is the procedure; obligations are Art 53)",
    "Article 55(1)(a) attaches the systemic-risk duties to the compute threshold "
    "(withdrawn: the FLOP presumption is in Art 51(2))",
    "Art 99(4) is the Article 5 prohibition tier and Art 99(3) is other obligations "
    "(withdrawn: transposed; 99(3) is Article 5, 99(4) is other obligations)",
    "Article 4 requires a 'sufficient level' of AI literacy sized to technical "
    "knowledge (withdrawn: Art 4 was replaced in full and mandates no level)",
    "Annex XI classifies GPAI models with systemic risk "
    "(withdrawn: Annex XI is technical documentation; criteria are Annex XIII)",
    "Chapter V, Section 2 governs GPAI models with systemic risk "
    "(withdrawn: it is Section 3)",
)

ARTICLE_MAP: dict[str, int] = {
    "ai_literacy": 4,
    "prohibited_ai_practices": 5,
    "high_risk_classification": 6,
    "risk_management_system": 9,
    "data_and_data_governance": 10,
    "technical_documentation": 11,
    "record_keeping": 12,
    "transparency_to_deployers": 13,
    "human_oversight": 14,
    "accuracy_robustness_cybersecurity": 15,
    "provider_obligations": 16,
    "quality_management_system": 17,
    "documentation_keeping": 18,
    "authorised_representative": 22,
    "responsibility_along_the_value_chain_provider_becoming_deployer": 25,
    "deployer_obligations": 26,
    "fundamental_rights_impact_assessment": 27,
    "conformity_assessment": 43,
    "eu_declaration_of_conformity": 47,
    "ce_marking": 48,
    "registration_in_the_eu_database": 49,
    "transparency_obligations_for_certain_ai_systems": 50,
    "classification_of_gpai_models_with_systemic_risk": _GPAI[
        "classification_of_gpai_models_with_systemic_risk"
    ],
    "procedure_for_gpai_models_with_systemic_risk": _GPAI[
        "procedure_for_gpai_models_with_systemic_risk"
    ],
    "obligations_for_providers_of_gpai_models": _GPAI[
        "obligations_for_providers_of_gpai_models"
    ],
    "obligations_for_providers_of_gpai_models_with_systemic_risk": _GPAI[
        "obligations_for_providers_of_gpai_models_with_systemic_risk"
    ],
    "competent_authority_designation": 70,
    "administrative_fines_and_penalty_tiers": 99,
}

#: Concept -> the Art 99 paragraph that carries it. Paragraph attribution was
#: transposed in the previous version, so it now lives in the dated excerpt file
#: rather than in prose in this module.
ART99_PARAGRAPH_MAP: dict[str, str] = {
    "prohibited_practices_article_5": _ART99["prohibited_practices_article_5"],
    "other_obligations_including_high_risk_and_article_50": _ART99[
        "other_obligations_including_high_risk_and_article_50"
    ],
    "supply_of_incorrect_or_misleading_information_to_authorities": _ART99[
        "supply_of_incorrect_or_misleading_information"
    ],
}

# Published Art 99 ceilings, per tier. Conditional presentation only — these are
# maximums published in the Regulation, not an exposure assessment.
# UNVERIFIED for counsel: Art 99(6) adjustment factors, the undertaking cap,
# the SME / start-up cap, and which tier an actual breach would fall into.
ART99_PENALTY_TIERS: dict[str, tuple[float, float]] = {
    "prohibited_practices_article_5": (35_000_000, 0.07),
    "other_obligations_including_high_risk_and_article_50": (15_000_000, 0.03),
    "supply_of_incorrect_or_misleading_information_to_authorities": (
        7_500_000,
        0.01,
    ),
}

UNVERIFIED_QUESTIONS = (
    "Which Art 99 tier would apply to a given breach, and on what facts?",
    "Do any Art 99(7) adjustment factors, the undertaking cap, or the Art 99(6) "
    "SME / start-up and Art 99(6a) SMC caps apply to this undertaking?",
    "Is the Art 51(2) compute threshold engaged by the upstream model, and "
    "measured how? (It is not in Art 55(1); that attribution is withdrawn.)",
    "Which articles carry the GPAI provider obligations in the consolidated text "
    "(CD-010)?",
    "Does Art 4, as replaced, mandate any specific level of AI literacy "
    "(CD-015)?",
    "Is the system high-risk under Art 6 and Annex I or Annex III for this "
    "intended use?",
    "Do the Art 27 FRIA conditions hold for this deployer and this use?",
    "Is the Art 50 transparency duty engaged, and by whom, for this channel?",
    "Which Irish body is a designated market surveillance or fundamental rights "
    "authority for this system, and is it confirmed in a published instrument?",
)


class RiskCategory(Enum):
    """EU AI Act risk categories — declared by the caller, not determined here."""
    PROHIBITED = "prohibited"  # Article 5
    HIGH_RISK = "high_risk"  # Article 6
    LIMITED_RISK = "limited_risk"  # Article 50
    MINIMAL_RISK = "minimal_risk"  # No AI Act obligations identified


@dataclass
class AISystem:
    """Facts declared by the caller about an AI system.

    Every field is an unverified input. Nothing here is a classification.
    ``deployer_*`` and ``is_annex_iii_5bc`` exist only to express the Art 27
    conditions; they do not decide whether a FRIA is required.
    """
    name: str
    purpose: str
    risk_category: RiskCategory
    is_general_purpose: bool = False
    deployer_is_public_body: bool = False
    deployer_provides_public_services: bool = False
    is_annex_iii_5bc: bool = False  # Annex III(5)(b) credit scoring / (5)(c) insurance pricing
    source_notes: dict = field(default_factory=dict)

    def needs_conformity_assessment(self) -> bool:
        """True if a conformity assessment (Art 43) would be indicated.

        Conditional indicator, not a determination: it follows the
        caller-declared ``risk_category`` only.
        """
        return self.risk_category == RiskCategory.HIGH_RISK

    def needs_fundamental_rights_impact_assessment(self) -> bool:
        """Conditional indicator for FRIA (Art 27) — NOT a requirement finding.

        Art 27 is not a universal duty. It is directed at deployers that are
        bodies governed by public law or private entities providing public
        services, and to deployers of certain high-risk systems under Art 6(2).
        Whether those conditions hold for a given deployer and use is a legal
        determination reserved to counsel; this method only mirrors the
        conditions the caller has declared.
        """
        if self.risk_category != RiskCategory.HIGH_RISK:
            return False
        return (
            self.deployer_is_public_body
            or self.deployer_provides_public_services
            or self.is_annex_iii_5bc
        )

    def needs_transparency_disclosure(self) -> bool:
        """Conditional indicator for transparency obligations (Art 50, 13)."""
        return self.risk_category in (RiskCategory.LIMITED_RISK, RiskCategory.HIGH_RISK)

    def needs_human_oversight(self) -> bool:
        """Conditional indicator for the human-oversight design duty (Art 14)."""
        return self.risk_category == RiskCategory.HIGH_RISK

    def needs_ce_marking(self) -> bool:
        """Conditional indicator for CE marking (Art 48)."""
        return self.risk_category == RiskCategory.HIGH_RISK

    def needs_ai_literacy(self) -> bool:
        """Conditional indicator for Art 4 AI literacy.

        Art 4 reaches providers and deployers across the Act; it is not a
        high-risk-only duty. The duty itself stays with the party that owes it.
        """
        return True

    def needs_deployer_obligations(self) -> bool:
        """Conditional indicator for Art 26 deployer obligations (high-risk use)."""
        return self.risk_category == RiskCategory.HIGH_RISK

    def get_applicable_articles(self) -> list[str]:
        """Articles that MAY apply, given the declared facts.

        This is a prompt for counsel review, not a scope determination.
        """
        articles = [
            f"Article {ARTICLE_MAP['ai_literacy']} - AI Literacy "
            "(condition met; duty stays with the provider or deployer)",
        ]
        if self.risk_category == RiskCategory.PROHIBITED:
            articles.append(
                f"Article {ARTICLE_MAP['prohibited_ai_practices']} - Prohibited AI Practices"
            )
        if self.risk_category == RiskCategory.HIGH_RISK:
            articles.extend([
                f"Article {ARTICLE_MAP['high_risk_classification']} - High-Risk AI Systems",
                f"Article {ARTICLE_MAP['responsibility_along_the_value_chain_provider_becoming_deployer']}"
                " - Responsibility Along the Value Chain (role can shift)",
                f"Article {ARTICLE_MAP['deployer_obligations']} - Deployer Obligations",
                f"Article {ARTICLE_MAP['risk_management_system']} - Risk Management System",
                f"Article {ARTICLE_MAP['data_and_data_governance']} - Data and Data Governance",
                f"Article {ARTICLE_MAP['technical_documentation']} - Technical Documentation",
                f"Article {ARTICLE_MAP['record_keeping']} - Record-Keeping",
                f"Article {ARTICLE_MAP['transparency_to_deployers']}"
                " - Transparency and Provision of Information",
                f"Article {ARTICLE_MAP['human_oversight']} - Human Oversight",
                f"Article {ARTICLE_MAP['accuracy_robustness_cybersecurity']}"
                " - Accuracy, Robustness and Cybersecurity",
                f"Article {ARTICLE_MAP['provider_obligations']} - Provider Obligations",
                f"Article {ARTICLE_MAP['quality_management_system']}"
                " - Quality Management System",
                f"Article {ARTICLE_MAP['documentation_keeping']} - Documentation Keeping",
                f"Article {ARTICLE_MAP['authorised_representative']} - Authorised Representatives",
                f"Article {ARTICLE_MAP['conformity_assessment']} - Conformity Assessment",
                f"Article {ARTICLE_MAP['eu_declaration_of_conformity']}"
                " - EU Declaration of Conformity",
                f"Article {ARTICLE_MAP['ce_marking']} - CE Marking",
                f"Article {ARTICLE_MAP['registration_in_the_eu_database']} - Registration",
                f"Article {ARTICLE_MAP['administrative_fines_and_penalty_tiers']}"
                " - Administrative Fines (published ceilings; see art99_penalty_tiers)",
            ])
            if self.needs_fundamental_rights_impact_assessment():
                articles.append(
                    f"Article {ARTICLE_MAP['fundamental_rights_impact_assessment']}"
                    " - Fundamental Rights Impact Assessment"
                    " (conditional on declared public-law / public-services or"
                    " Art 6(2) conditions; confirm with counsel)"
                )
        if self.risk_category == RiskCategory.LIMITED_RISK:
            articles.append(
                f"Article {ARTICLE_MAP['transparency_obligations_for_certain_ai_systems']}"
                " - Transparency Obligations for Certain AI Systems"
            )
        if self.is_general_purpose:
            articles.extend([
                f"Article {ARTICLE_MAP['classification_of_gpai_models_with_systemic_risk']}"
                " - Classification of GPAI Models with Systemic Risk",
                f"Article {ARTICLE_MAP['procedure_for_gpai_models_with_systemic_risk']}"
                " - Procedure for GPAI Models with Systemic Risk",
                f"Article {ARTICLE_MAP['obligations_for_providers_of_gpai_models']}"
                " - Obligations for Providers of GPAI Models"
                " (includes the copyright-policy obligation and the open-source"
                " carve-out; article attribution UNVERIFIED, see CD-010)",
                f"Article {ARTICLE_MAP['obligations_for_providers_of_gpai_models_with_systemic_risk']}"
                " - Obligations for GPAI Models with Systemic Risk"
                " (systemic-risk classification UNVERIFIED; the compute"
                " threshold sits in the classification article, not here,"
                " and no numeric value is modelled)",
            ])
        return articles

    def get_maximum_fine(self) -> tuple[float, float]:
        """Published Art 99 ceiling for the DECLARED category, as
        (amount_eur, pct_of_turnover), whichever is higher.

        Art 99(3): Article 5 prohibited-practice violations: EUR 35M / 7%.
        Art 99(4): other obligations, incl. high-risk obligations and Art 50
        transparency breaches: EUR 15M / 3%.
        Art 99(5): misleading information to authorities: EUR 7.5M / 1%.

        This is a published ceiling, not an assessed, expected, or probable
        penalty. The applicable tier, any Art 99(7) adjustment factor, and any
        undertaking or SME/start-up cap are UNVERIFIED — see
        ``art99_penalty_tiers`` on the report envelope and CD-014.
        """
        if self.risk_category == RiskCategory.PROHIBITED:
            return ART99_PENALTY_TIERS["prohibited_practices_article_5"]
        return ART99_PENALTY_TIERS[
            "other_obligations_including_high_risk_and_article_50"
        ]


class IrelandAIActCompliance:
    """EU AI Act compliance *indicator* builder for Ireland (non-authoritative)."""

    ROSTER_STATUS = (
        "PROVISIONAL and UNVERIFIED — names are existing Irish public bodies, "
        "listed as a research starting point only. No entry is verified as a "
        "designated market surveillance authority or fundamental rights body "
        "under Art 70. Counsel must confirm the current designation instrument."
    )

    def __init__(self):
        self.ai_office_url = "https://digital-strategy.ec.europa.eu/en/policies/ai-office"
        # Sectors, not designations. Each entry is a real Irish public body whose
        # sector is plausibly relevant; the AI Act role is UNVERIFIED.
        self.competent_authorities = {
            "Department of Enterprise, Trade and Employment (policy lead)":
                "policy owner; AI Act market-surveillance designation UNVERIFIED",
            "Central Bank of Ireland": "financial services AI systems; designation UNVERIFIED",
            "Commission for Communications Regulation (ComReg)":
                "telecommunications and electronic communications; designation UNVERIFIED",
            "Coimisiun na Mean": "media and broadcasting; designation UNVERIFIED",
            "Health and Safety Authority (HSA)":
                "workplace health and safety; designation UNVERIFIED",
            "Health Products Regulatory Authority (HPRA)":
                "medical devices; designation UNVERIFIED",
            "Health Service Executive (HSE)": "healthcare delivery; designation UNVERIFIED",
            "Data Protection Commission (DPC)":
                "data protection; AI Act designation UNVERIFIED (GDPR role is separate)",
            "Environmental Protection Agency (EPA)":
                "environment; designation UNVERIFIED",
            "Revenue Commissioners": "tax and customs; designation UNVERIFIED",
            "National Transport Authority": "transport; designation UNVERIFIED",
            "Irish Aviation Authority": "aviation; designation UNVERIFIED",
            "Irish Human Rights and Equality Commission":
                "equality and human rights; designation UNVERIFIED",
            "National Disability Authority": "disability rights; designation UNVERIFIED",
            "Ombudsman for Children": "children's rights; designation UNVERIFIED",
        }

    def check_compliance(self, system: AISystem) -> dict:
        """Build a NON-AUTHORITATIVE compliance-indicator report.

        The report deliberately has no ``compliant``/``non_compliant`` verdict:
        ``verdict`` is always ``"not_assessed"``.
        """
        max_amount, max_pct = system.get_maximum_fine()
        return {
            "legal_notice": LEGAL_NOTICE,
            "as_of": AS_OF,
            "counsel_status": COUNSEL_STATUS,
            "sources": list(SOURCES),
            "requires_counsel_review": REQUIRES_COUNSEL_REVIEW,
            "authoritative": False,
            "verdict": "not_assessed",
            "verdict_note": (
                "This tool does not assess compliance. It surfaces conditional "
                "indicators from caller-declared facts for counsel review."
            ),
            "system_name": system.name,
            "risk_category_declared_by_caller": system.risk_category.value,
            "risk_classification_note": (
                "The risk category is an unverified caller input. Classification "
                "under Art 6 and Annex I/III is a legal determination."
            ),
            "applicable_articles": system.get_applicable_articles(),
            "conditional_indicators": {
                "ai_literacy_article_4": system.needs_ai_literacy(),
                "conformity_assessment_article_43": system.needs_conformity_assessment(),
                "fria_article_27_conditional": (
                    system.needs_fundamental_rights_impact_assessment()
                ),
                "fria_condition_note": (
                    "Art 27 is not a universal duty. The conditions are a "
                    "public-law body / public-services provider deployer, or a "
                    "deployer of a high-risk system within Art 6(2). Counsel "
                    "confirms whether they hold here; this flag is not a finding."
                ),
                "transparency_article_50_13": system.needs_transparency_disclosure(),
                "human_oversight_article_14": system.needs_human_oversight(),
                "deployer_obligations_article_26": system.needs_deployer_obligations(),
                "ce_marking_article_48": system.needs_ce_marking(),
            },
            "art99_penalty_tiers": {
                "presentation": "conditional",
                "basis": "Art 99 published ceilings — not an assessed exposure",
                "tiers": {
                    tier: {
                        "amount_eur": amount,
                        "pct_of_turnover": pct,
                        "paragraph": ART99_PARAGRAPH_MAP.get(tier, "UNVERIFIED"),
                    }
                    for tier, (amount, pct) in ART99_PENALTY_TIERS.items()
                },
                "applies_to_this_system": {
                    "amount_eur": max_amount,
                    "pct_of_turnover": max_pct,
                },
                "unverified_for_counsel": [
                    "Which tier a given breach would fall into",
                    "The Art 99 paragraph-to-tier mapping itself (CD-014)",
                    "Art 99(7) adjustment factors",
                    "The Art 99(6) SME / start-up cap and the Art 99(6a) SMC cap",
                    "Whether any fine is imposed, and in what amount",
                ],
            },
            "unverified_questions": list(UNVERIFIED_QUESTIONS),
            "competent_authorities": self._get_relevant_authorities(system),
            "competent_authority_roster_status": self.ROSTER_STATUS,
            "deadlines": self._get_deadlines(system),
            "next_steps": self._get_next_steps(system),
        }

    def _get_relevant_authorities(self, system: AISystem) -> list[str]:
        """Sector-relevant Irish bodies and EU-level oversight.

        Every name here is a real body; none is verified as a designated AI Act
        authority. Treat as a starting point for counsel's verification.
        """
        authorities = [
            "European AI Office (EU-level GPAI coordination and oversight) — "
            "name and role as recorded here are UNVERIFIED against a current "
            "EU source; confirm with counsel",
            "Irish designated market surveillance authorities (Art 70) — "
            "IDENTITY UNVERIFIED; see competent_authority_roster_status",
        ]
        purpose = system.purpose.lower()
        if "financial" in purpose or "fintech" in purpose:
            authorities.append("Central Bank of Ireland (designation UNVERIFIED)")
        if "health" in purpose:
            authorities.append("Health Service Executive (designation UNVERIFIED)")
        if "consumer" in purpose:
            authorities.append(
                "Commission for Competition and Consumer Protection (CCPC) "
                "(designation UNVERIFIED)"
            )
        if "telecom" in purpose or "email" in purpose:
            authorities.append(
                "Commission for Communications Regulation (ComReg) "
                "(designation UNVERIFIED)"
            )
        if "data" in purpose or "privacy" in purpose:
            authorities.append(
                "Data Protection Commission (DPC) — AI Act designation UNVERIFIED; "
                "its GDPR supervisory role is a separate legal question"
            )
        return authorities

    def _get_deadlines(self, system: AISystem) -> dict:
        """Phased applicability dates applicable to the declared facts.

        Dates are as-of 2026-09-22 against EUR-Lex 32024R1689 as amended by
        32026R1744. Confirm current dates before any customer-facing use.
        """
        deadlines = {
            "as_of": AI_ACT_DATES["as_of"],
            "prohibited_practices": AI_ACT_DATES["prohibited_practices"],
            "source": "EUR-Lex 32024R1689 as amended by 32026R1744; confirm currency",
        }
        if system.is_general_purpose:
            deadlines["gpai"] = AI_ACT_DATES["gpai"]
        if system.needs_transparency_disclosure():
            deadlines["art50"] = AI_ACT_DATES["art50"]
        if system.risk_category == RiskCategory.HIGH_RISK:
            deadlines["annex_iii_high_risk"] = AI_ACT_DATES["annex_iii_high_risk"]
            deadlines["annex_i"] = AI_ACT_DATES["annex_i"]
        return deadlines

    def _get_next_steps(self, system: AISystem) -> list[str]:
        """Questions and preparation steps for a counsel review.

        These are not instructions to the reader's compliance team and not a
        compliance programme.
        """
        steps = [
            "0. Route this report to qualified EU/Irish counsel together with the "
            "declared facts. No step below is a compliance conclusion.",
        ]
        if system.risk_category == RiskCategory.HIGH_RISK:
            steps.extend([
                "1. Ask counsel whether a fundamental rights impact assessment "
                "(Art 27) applies — the duty is conditional on the deployer being "
                "a public-law body or a public-services provider, or on the use "
                "falling within Art 6(2); it is not a universal requirement",
                "2. Ask counsel to confirm whether technical documentation under "
                "Article 11 is required for this use case and in what form",
                "3. Ask counsel to scope the risk-management system (Article 9) "
                "against the actual intended use",
                "4. Confirm which human-oversight measures (Article 14) are "
                "expected, and who owns them operationally",
                "5. Confirm whether a conformity assessment (Article 43) and "
                "registration (Article 49) apply, and in which role",
                "6. Confirm CE marking (Article 48) and the EU declaration of "
                "conformity (Article 47) if applicable",
            ])
        elif system.risk_category == RiskCategory.LIMITED_RISK:
            steps.extend([
                "1. Ask counsel whether an Article 50 transparency duty applies "
                "to this channel, and who owes it",
                "2. Document system capabilities and limitations as an input, not "
                "as a compliance record",
            ])
        else:
            steps.append(
                "1. Ask counsel whether any AI Act duty reaches this use case; "
                "Art 4 AI literacy duties are the most commonly overlooked and "
                "still apply to the provider or deployer"
            )
        steps.append(
            "Final step: record the counsel outcome in legal/COUNSEL-DECISION-LOG.md "
            "and update playbooks/CLAIM-REGISTER.md before any customer-facing use."
        )
        return steps
