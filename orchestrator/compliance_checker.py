"""EU AI Act compliance checker for Ireland."""
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional


AS_OF = "2026-09-22"

AI_ACT_DATES = {
    "as_of": AS_OF,
    "prohibited_practices": "2025-02-02",
    "gpai": "2025-08-02",
    "annex_iii_high_risk": "2027-12-02",
    "annex_i": "2028-08-02",
    "art50": "2026-08-02",
}


class RiskCategory(Enum):
    """EU AI Act risk categories."""
    PROHIBITED = "prohibited"  # Article 5
    HIGH_RISK = "high_risk"  # Article 6
    LIMITED_RISK = "limited_risk"  # Article 50
    MINIMAL_RISK = "minimal_risk"  # No obligations


@dataclass
class AISystem:
    """An AI system subject to EU AI Act."""
    name: str
    purpose: str
    risk_category: RiskCategory
    is_general_purpose: bool = False
    is_open_source: bool = False
    training_compute_flops: float = 0.0  # Total training compute in FLOPs
    deployer_is_public_body: bool = False
    deployer_provides_public_services: bool = False
    is_annex_iii_5bc: bool = False  # Annex III(5)(b) credit scoring / (5)(c) insurance pricing
    
    def needs_conformity_assessment(self) -> bool:
        """Check if system needs conformity assessment (Art 43)."""
        return self.risk_category == RiskCategory.HIGH_RISK
    
    def needs_fundamental_rights_impact_assessment(self) -> bool:
        """Check if FRIA (Art 27) is required.

        FRIA applies only to deployers that are public bodies or private
        entities providing public services, or to Annex III(5)(b)/(c) systems
        (credit scoring; life and health insurance risk assessment and
        pricing). It is NOT triggered by every high-risk flag.
        """
        if self.risk_category != RiskCategory.HIGH_RISK:
            return False
        return (
            self.deployer_is_public_body
            or self.deployer_provides_public_services
            or self.is_annex_iii_5bc
        )
    
    def needs_transparency_disclosure(self) -> bool:
        """Check if transparency obligations apply."""
        return self.risk_category in (RiskCategory.LIMITED_RISK, RiskCategory.HIGH_RISK)
    
    def needs_human_oversight(self) -> bool:
        """Check if human oversight is required."""
        return self.risk_category == RiskCategory.HIGH_RISK
    
    def needs_ce_marking(self) -> bool:
        """Check if CE marking is required."""
        return self.risk_category == RiskCategory.HIGH_RISK
    
    def get_applicable_articles(self) -> list[str]:
        """Get list of applicable EU AI Act articles."""
        articles = []
        if self.risk_category == RiskCategory.PROHIBITED:
            articles.append("Article 5 - Prohibited AI Practices")
        if self.risk_category == RiskCategory.HIGH_RISK:
            articles.extend([
                "Article 6 - High-Risk AI Systems",
                "Article 8 - Compliance with Obligations",
                "Article 9 - Risk Management System",
                "Article 10 - Data and Data Governance",
                "Article 11 - Technical Documentation",
                "Article 12 - Record-Keeping",
                "Article 13 - Transparency and Provision of Information",
                "Article 14 - Human Oversight",
                "Article 15 - Accuracy, Robustness and Cybersecurity",
                "Article 16 - Provider Obligations",
                "Article 17 - Quality Management System",
                "Article 18 - Documentation Keeping",
                "Article 22 - Authorised Representatives",
                "Article 43 - Conformity Assessment",
                "Article 47 - EU Declaration of Conformity",
                "Article 48 - CE Marking",
                "Article 49 - Registration",
                "Article 99 - Administrative Fines"
            ])
            if self.needs_fundamental_rights_impact_assessment():
                articles.append("Article 27 - Fundamental Rights Impact Assessment")
        if self.risk_category == RiskCategory.LIMITED_RISK:
            articles.append("Article 50 - Transparency Obligations")
        if self.is_general_purpose:
            articles.extend([
                "Article 51 - General-Purpose AI Models",
                "Article 52 - Transparency Obligations for GPAI",
                "Article 53 - Technical Documentation for GPAI"
            ])
        return articles
    
    def get_maximum_fine(self) -> tuple[float, float]:
        """Get maximum fine for non-compliance as (amount_eur, pct_of_turnover),
        whichever is higher (Art 99).

        Art 99(4): Article 5 prohibited-practice violations: EUR 35M / 7%.
        Art 99(3): other obligations, incl. high-risk obligation and Art 50
        transparency breaches: EUR 15M / 3%.
        Art 99(5): misleading information to authorities: EUR 7.5M / 1%.
        """
        if self.risk_category == RiskCategory.PROHIBITED:
            return (35_000_000, 0.07)  # Art 99(4)
        return (15_000_000, 0.03)  # Art 99(3); Art 99(5) misleading info: 7.5M / 1%


class IrelandAIActCompliance:
    """EU AI Act compliance checker for Ireland."""
    
    def __init__(self):
        self.ai_office_url = "https://digital-strategy.ec.europa.eu/en/policies/ai-office"
        self.competent_authorities = {
            "DETE": "Department of Enterprise, Tourism and Employment (policy lead)",
            "Central Bank of Ireland": "Financial services AI systems",
            "CCPC": "Consumer protection and competition",
            "DPC": "Data protection and privacy",
            "HSA": "Health and safety AI systems",
            "ComReg": "Communications and media",
            "CER": "Energy regulation",
            "IAA": "Aviation AI systems",
            "Revenue": "Tax and customs AI systems"
        }
    
    def check_compliance(self, system: AISystem) -> dict:
        """Run full compliance check on an AI system."""
        max_amount, max_pct = system.get_maximum_fine()
        return {
            "system_name": system.name,
            "risk_category": system.risk_category.value,
            "applicable_articles": system.get_applicable_articles(),
            "requirements": {
                "conformity_assessment": system.needs_conformity_assessment(),
                "fria": system.needs_fundamental_rights_impact_assessment(),
                "transparency": system.needs_transparency_disclosure(),
                "human_oversight": system.needs_human_oversight(),
                "ce_marking": system.needs_ce_marking()
            },
            "maximum_fine": {
                "amount_eur": max_amount,
                "pct_of_turnover": max_pct,
            },
            "competent_authorities": self._get_relevant_authorities(system),
            "deadlines": self._get_deadlines(system),
            "next_steps": self._get_next_steps(system)
        }
    
    def _get_relevant_authorities(self, system: AISystem) -> list[str]:
        """Get relevant competent authorities for the system."""
        authorities = [
            "European AI Office (EU-level GPAI oversight)",
            "Irish designated market surveillance authorities (Art 70)",
        ]
        if "financial" in system.purpose.lower():
            authorities.append("Central Bank of Ireland")
        if "health" in system.purpose.lower():
            authorities.append("Health Service Executive (HSE)")
        if "consumer" in system.purpose.lower():
            authorities.append("CCPC")
        return authorities
    
    def _get_deadlines(self, system: AISystem) -> dict:
        """Get deadlines applicable to this system, derived from AI_ACT_DATES."""
        deadlines = {
            "as_of": AI_ACT_DATES["as_of"],
            "prohibited_practices": AI_ACT_DATES["prohibited_practices"],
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
        """Get recommended next steps."""
        steps = []
        if system.risk_category == RiskCategory.HIGH_RISK:
            steps.append(
                "1. If the deployer is a public body, a private entity providing "
                "public services, or this is an Annex III(5)(b)/(c) system: "
                "conduct a fundamental rights impact assessment (Art 27)"
            )
            steps.extend([
                "2. Prepare technical documentation per Article 11",
                "3. Implement risk management system per Article 9",
                "4. Establish human oversight measures per Article 14",
                "5. Conduct conformity assessment per Article 43",
                "6. Register in EU database per Article 49",
                "7. Affix CE marking per Article 48"
            ])
        elif system.risk_category == RiskCategory.LIMITED_RISK:
            steps.extend([
                "1. Ensure transparency disclosures per Article 50",
                "2. Inform users they are interacting with AI",
                "3. Document system capabilities and limitations"
            ])
        else:
            steps.append(
                "1. Monitor guidance from the European AI Office and Irish "
                "designated market surveillance authorities (Art 70)"
            )
        return steps
