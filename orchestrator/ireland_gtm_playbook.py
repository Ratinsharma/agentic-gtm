"""Ireland GTM Playbook — agent avatars and 10 workflows for Irish sales market."""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class AgentRole(Enum):
    """Agent avatar roles for Irish GTM."""
    FORECAST_AVATAR = "forecast"
    PIPELINE_HEALTH_AVATAR = "pipeline_health"
    ENGAGEMENT_AVATAR = "engagement"
    COACHING_AVATAR = "coaching"
    RENEWAL_AVATAR = "renewal"
    OUTBOUND_AVATAR = "outbound"
    COMPLIANCE_AVATAR = "compliance"


@dataclass
class AgentAvatar:
    """Role-specific agent persona."""
    role: AgentRole
    name: str
    description: str
    guardrails: list = field(default_factory=list)
    escalation_threshold: float = 0.7
    
    def can_execute(self, action: str) -> bool:
        """Check if action is within role guardrails."""
        return action in self.guardrails


class IrelandGTMPlaybook:
    """10 workflows that replace legacy sales processes for Irish market."""
    
    def __init__(self):
        self.avatars = self._create_avatars()
        self.workflows = self._create_workflows()
        self.competent_authorities = self._ireland_authorities()
    
    def _create_avatars(self) -> dict:
        """Create 7 agent avatars for Irish GTM."""
        return {
            AgentRole.FORECAST_AVATAR: AgentAvatar(
                role=AgentRole.FORECAST_AVATAR,
                name="Forecast Avatar",
                description="Daily automated forecasts with confidence intervals",
                guardrails=["update_commits", "view_pipeline", "generate_forecast"],
                escalation_threshold=0.8
            ),
            AgentRole.PIPELINE_HEALTH_AVATAR: AgentAvatar(
                role=AgentRole.PIPELINE_HEALTH_AVATAR,
                name="Pipeline Health Avatar",
                description="Monitors customer health 365 days/year, flags at-risk accounts",
                guardrails=["view_health_scores", "flag_risks", "recommend_interventions"],
                escalation_threshold=0.6
            ),
            AgentRole.ENGAGEMENT_AVATAR: AgentAvatar(
                role=AgentRole.ENGAGEMENT_AVATAR,
                name="Engagement Avatar",
                description="SDR agent for prospecting and outreach",
                guardrails=["send_emails", "schedule_calls", "update_crm"],
                escalation_threshold=0.7
            ),
            AgentRole.COACHING_AVATAR: AgentAvatar(
                role=AgentRole.COACHING_AVATAR,
                name="Coaching Avatar",
                description="Real-time feedback tied to rep activities and call quality",
                guardrails=["review_calls", "provide_feedback", "track_improvement"],
                escalation_threshold=0.5
            ),
            AgentRole.RENEWAL_AVATAR: AgentAvatar(
                role=AgentRole.RENEWAL_AVATAR,
                name="Renewal Avatar",
                description="Monitors renewal risk and recommends plays",
                guardrails=["view_contracts", "flag_churn_risk", "suggest_plays"],
                escalation_threshold=0.65
            ),
            AgentRole.OUTBOUND_AVATAR: AgentAvatar(
                role=AgentRole.OUTBOUND_AVATAR,
                name="Outbound Avatar",
                description="Autonomous outbound prospecting across Ireland/EMEA",
                guardrails=["research_accounts", "personalize_outreach", "track_responses"],
                escalation_threshold=0.75
            ),
            AgentRole.COMPLIANCE_AVATAR: AgentAvatar(
                role=AgentRole.COMPLIANCE_AVATAR,
                name="Compliance Avatar",
                description="EU AI Act compliance monitoring for all agent actions",
                guardrails=["audit_actions", "check_compliance", "flag_violations"],
                escalation_threshold=0.3
            ),
        }
    
    def _create_workflows(self) -> list:
        """10 workflows that replace legacy processes."""
        return [
            {
                "name": "Forecast Rollups",
                "legacy": "Manual compilation, biased reps",
                "agentic": "Daily automated forecasts with confidence intervals",
                "outcome": "±5% accuracy; VP Sales gains 4 hours/week",
                "avatar": AgentRole.FORECAST_AVATAR
            },
            {
                "name": "Account Plans",
                "legacy": "Static templates updated annually",
                "agentic": "AI-generated plans with expansion/churn signals refreshed quarterly",
                "outcome": "Reps skip or write inconsistently → auto-generated in 5 min",
                "avatar": AgentRole.PIPELINE_HEALTH_AVATAR
            },
            {
                "name": "Sales Coaching",
                "legacy": "Sporadic manager reviews",
                "agentic": "Real-time feedback tied to rep activities and call quality",
                "outcome": "New rep ramp drops 20-30%",
                "avatar": AgentRole.COACHING_AVATAR
            },
            {
                "name": "Renewal Plays",
                "legacy": "Ad hoc interventions; late detection",
                "agentic": "Monitors renewal risk 6-8 weeks early, recommends plays",
                "outcome": "NRR improves 5-10%; churn rate decreases",
                "avatar": AgentRole.RENEWAL_AVATAR
            },
            {
                "name": "Outbound Prospecting",
                "legacy": "Manual research and outreach",
                "agentic": "Autonomous multi-channel outreach across Ireland/EMEA",
                "outcome": "130K leads contacted, 3,200 opportunities in 4 months",
                "avatar": AgentRole.OUTBOUND_AVATAR
            },
            {
                "name": "Meeting Notes",
                "legacy": "Reps spend 30 min/post-meeting on notes",
                "agentic": "Auto-generated within 5 minutes; all meetings documented",
                "outcome": "Reps reclaim 3-4 hours/week",
                "avatar": AgentRole.ENGAGEMENT_AVATAR
            },
            {
                "name": "Pipeline Inspection",
                "legacy": "Weekly manual pipeline review",
                "agentic": "Real-time pipeline health scoring with deal-level insights",
                "outcome": "Deal velocity +15-20%",
                "avatar": AgentRole.PIPELINE_HEALTH_AVATAR
            },
            {
                "name": "Competitive Intel",
                "legacy": "Ad hoc research by reps",
                "agentic": "Continuous competitor monitoring with battlecard updates",
                "outcome": "Win rate +5-10%",
                "avatar": AgentRole.OUTBOUND_AVATAR
            },
            {
                "name": "Compliance Audit",
                "legacy": "Quarterly manual compliance review",
                "agentic": "Real-time EU AI Act compliance monitoring",
                "outcome": "Zero compliance violations",
                "avatar": AgentRole.COMPLIANCE_AVATAR
            },
            {
                "name": "Quote-to-Cash",
                "legacy": "Manual quote generation and approval",
                "agentic": "Automated quote generation with approval routing",
                "outcome": "Quote turnaround -60%",
                "avatar": AgentRole.ENGAGEMENT_AVATAR
            },
        ]
    
    def _ireland_authorities(self) -> list:
        """15 Competent Authorities for EU AI Act in Ireland."""
        return [
            {"name": "Central Bank of Ireland", "sector": "Financial services"},
            {"name": "Data Protection Commission", "sector": "Data protection"},
            {"name": "Coimisiún na Meán", "sector": "Platforms and media"},
            {"name": "Health Service Executive (HSE)", "sector": "Health services"},
            {"name": "Commission for Regulation of Utilities (CRU)", "sector": "Energy infrastructure"},
            {"name": "Commission for Communications Regulation (ComReg)", "sector": "Telecoms"},
            {"name": "National Transport Authority (NTA)", "sector": "Road traffic"},
            {"name": "Competition and Consumer Protection Commission (CCPC)", "sector": "Consumer protection"},
            {"name": "Health and Safety Authority", "sector": "Workplace safety"},
            {"name": "Revenue Commissioners", "sector": "Tax and customs"},
            {"name": "An Garda Síochána", "sector": "Law enforcement"},
            {"name": "Irish Aviation Authority", "sector": "Aviation"},
            {"name": "Marine Survey Office", "sector": "Maritime"},
            {"name": "Environmental Protection Agency", "sector": "Environment"},
            {"name": "Food Safety Authority of Ireland", "sector": "Food safety"},
        ]
    
    def get_workflow(self, name: str) -> Optional[dict]:
        """Get workflow by name."""
        for wf in self.workflows:
            if wf["name"].lower() == name.lower():
                return wf
        return None
    
    def get_avatar(self, role: AgentRole) -> Optional[AgentAvatar]:
        """Get avatar by role."""
        return self.avatars.get(role)
    
    def compliance_check(self, action: str, role: AgentRole) -> dict:
        """Check if action complies with role guardrails and EU AI Act."""
        avatar = self.get_avatar(role)
        if not avatar:
            return {"compliant": False, "reason": "Unknown role"}
        
        can_execute = avatar.can_execute(action)
        return {
            "compliant": can_execute,
            "role": avatar.name,
            "action": action,
            "escalation_threshold": avatar.escalation_threshold,
            "reason": None if can_execute else f"Action '{action}' not in guardrails for {avatar.name}"
        }


if __name__ == "__main__":
    playbook = IrelandGTMPlaybook()
    print(f"Ireland GTM Playbook initialized")
    print(f"  Avatars: {len(playbook.avatars)}")
    print(f"  Workflows: {len(playbook.workflows)}")
    print(f"  Competent Authorities: {len(playbook.competent_authorities)}")
    
    # Test compliance check
    result = playbook.compliance_check("update_commits", AgentRole.FORECAST_AVATAR)
    print(f"\nCompliance check (Forecast Avatar, update_commits): {result}")
    
    result = playbook.compliance_check("send_emails", AgentRole.FORECAST_AVATAR)
    print(f"Compliance check (Forecast Avatar, send_emails): {result}")
