"""EU AI Act compliance checker for Ireland."""
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional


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
    
    def needs_conformity_assessment(self) -> bool:
        """Check if system needs conformity assessment."""
        return self.risk_category == RiskCategory.HIGH_RISK
    
    def needs_fundamental_rights_impact_assessment(self) -> bool:
        """Check if FRIA is required."""
        return self.risk_category == RiskCategory.HIGH_RISK
    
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
                "Article 18 - Conformity Assessment",
                "Article 19 - CE Marking",
                "Article 20 - Registration",
                "Article 21 - EU Declaration of Conformity",
                "Article 29 - Authorised Representatives",
                "Article 65 - Administrative Fines"
            ])
        if self.risk_category == RiskCategory.LIMITED_RISK:
            articles.append("Article 50 - Transparency Obligations")
        if self.is_general_purpose:
            articles.extend([
                "Article 51 - General-Purpose AI Models",
                "Article 52 - Transparency Obligations for GPAI",
                "Article 53 - Technical Documentation for GPAI"
            ])
        return articles
    
    def get_maximum_fine(self) -> float:
        """Get maximum fine for non-compliance (EUR)."""
        if self.risk_category == RiskCategory.PROHIBITED:
            return 35_000_000  # €35M or 7% of global annual turnover
        if self.risk_category == RiskCategory.HIGH_RISK:
            return 15_000_000  # €15M or 3% of global annual turnover
        return 7_500_000  # €7.5M or 1% of global annual turnover


class IrelandAIActCompliance:
    """EU AI Act compliance checker for Ireland."""
    
    def __init__(self):
        self.ai_office_url = "https://www.gov.ie/en/department-of-enterprise-tourism-and-employment/"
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
            "maximum_fine_eur": system.get_maximum_fine(),
            "competent_authorities": self._get_relevant_authorities(system),
            "deadlines": self._get_deadlines(system),
            "next_steps": self._get_next_steps(system)
        }
    
    def _get_relevant_authorities(self, system: AISystem) -> list[str]:
        """Get relevant competent authorities for the system."""
        authorities = ["AI Office of Ireland (coordination)"]
        if "financial" in system.purpose.lower():
            authorities.append("Central Bank of Ireland")
        if "health" in system.purpose.lower():
            authorities.append("Health Service Executive (HSE)")
        if "consumer" in system.purpose.lower():
            authorities.append("CCPC")
        return authorities
    
    def _get_deadlines(self, system: AISystem) -> dict:
        """Get applicable deadlines."""
        return {
            "prohibited_practices": "2026-08-02",
            "general_purpose_ai": "2025-08-02",
            "high_risk_systems": "2027-08-02",
            "existing_systems": "2028-08-02"
        }
    
    def _get_next_steps(self, system: AISystem) -> list[str]:
        """Get recommended next steps."""
        steps = []
        if system.risk_category == RiskCategory.HIGH_RISK:
            steps.extend([
                "1. Conduct fundamental rights impact assessment (FRIA)",
                "2. Prepare technical documentation per Article 11",
                "3. Implement risk management system per Article 9",
                "4. Establish human oversight measures per Article 14",
                "5. Conduct conformity assessment per Article 18",
                "6. Register in EU database per Article 20",
                "7. Affix CE marking per Article 19"
            ])
        elif system.risk_category == RiskCategory.LIMITED_RISK:
            steps.extend([
                "1. Ensure transparency disclosures per Article 50",
                "2. Inform users they are interacting with AI",
                "3. Document system capabilities and limitations"
            ])
        else:
            steps.append("1. Monitor regulatory guidance from AI Office of Ireland")
        return steps
