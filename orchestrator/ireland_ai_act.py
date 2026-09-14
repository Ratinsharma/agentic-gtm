"""Ireland EU AI Act enforcement tracker."""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class CompetentAuthority:
    """A designated Competent Authority under the EU AI Act in Ireland."""
    name: str
    sector: str
    role: str  # Market Surveillance Authority or Fundamental Rights Authority
    status: str = "designated"  # designated, active, enforcing


class IrelandAIActTracker:
    """Track EU AI Act enforcement infrastructure in Ireland."""
    
    # 15 designated Competent Authorities (as of July 2026)
    AUTHORITIES = [
        CompetentAuthority("Central Bank of Ireland", "Financial Services", "MSA"),
        CompetentAuthority("Coimisiún na Meán", "Media & Broadcasting", "MSA"),
        CompetentAuthority("Commission for Communications Regulation", "Telecoms", "MSA"),
        CompetentAuthority("Health and Safety Authority", "Workplace Safety", "MSA"),
        CompetentAuthority("Health Products Regulatory Authority", "Medical Devices", "MSA"),
        CompetentAuthority("Health Services Executive", "Healthcare", "MSA"),
        CompetentAuthority("Irish Human Rights and Equality Commission", "Fundamental Rights", "FRA"),
        CompetentAuthority("National Disability Authority", "Disability Rights", "FRA"),
        CompetentAuthority("Ombudsman for Children", "Children's Rights", "FRA"),
        CompetentAuthority("Data Protection Commission", "Data Protection", "MSA"),
        CompetentAuthority("Environmental Protection Agency", "Environment", "MSA"),
        CompetentAuthority("Revenue Commissioners", "Tax & Customs", "MSA"),
        CompetentAuthority("Road Transport Authority", "Transport", "MSA"),
        CompetentAuthority("Tourism Regulatory Authority", "Tourism", "MSA"),
        CompetentAuthority("Minister for Enterprise, Tourism and Employment", "Enterprise", "MSA"),
    ]
    
    KEY_DATES = {
        "bill_published": "2026-06-17",
        "bill_enacted": "2026-07-21",
        "transparency_obligations": "2026-08-02",
        "full_enforcement": "2027-08-02",
    }
    
    def __init__(self):
        self.authorities = {ca.name: ca for ca in self.AUTHORITIES}
    
    def get_by_sector(self, sector: str) -> list[CompetentAuthority]:
        """Get authorities by sector."""
        return [ca for ca in self.authorities.values() if sector.lower() in ca.sector.lower()]
    
    def get_market_surveillance_authorities(self) -> list[CompetentAuthority]:
        """Get all MSAs."""
        return [ca for ca in self.authorities.values() if ca.role == "MSA"]
    
    def get_fundamental_rights_authorities(self) -> list[CompetentAuthority]:
        """Get all FRAs."""
        return [ca for ca in self.authorities.values() if ca.role == "FRA"]
    
    def get_compliance_checklist(self) -> dict:
        """Get compliance checklist for AI companies in Ireland."""
        return {
            "high_risk_systems": [
                "Conduct conformity assessment",
                "Establish risk management system",
                "Maintain technical documentation",
                "Implement human oversight",
                "Register in EU database",
            ],
            "transparency_obligations": [
                "Label AI-generated content (from Aug 2, 2026)",
                "Disclose AI interaction to users",
                "Provide machine-readable marking",
            ],
            "provider_obligations": [
                "Appoint authorized representative in EU",
                "Maintain quality management system",
                "Report serious incidents",
                "Conduct post-market monitoring",
            ],
            "ireland_specific": [
                "Engage with relevant Competent Authority",
                "Participate in AI Office regulatory sandbox",
                "Monitor sector-specific guidance",
            ],
        }
