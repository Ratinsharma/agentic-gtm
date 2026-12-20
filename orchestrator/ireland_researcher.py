"""SIMULATED demo agent — returns fixture data, not live research.

IrelandGTMResearcher sleeps briefly (asyncio.sleep) and returns a hardcoded
Ireland market fixture (e.g. "€2.1B AI market in Ireland (2026)") with a fixed
confidence score. IrelandAEOutbound returns a canned outbound sequence.
Neither performs live research or API calls; both exist as demo fixtures for
the Ireland GTM scenario.

Every figure in the fixture is UNVERIFIED demo data with no cited source, and
the ``competent_authorities`` count is the size of the PROVISIONAL roster in
``orchestrator.ireland_ai_act`` — not a statement about how many Irish AI Act
authorities exist. Nothing here is legal advice; do not use it in a
customer-facing or regulatory statement.
"""
import asyncio
from datetime import datetime, timezone
from typing import Dict

from orchestrator.agents import BaseAgent
from orchestrator.ireland_ai_act import IrelandAIActTracker
from orchestrator.models import ModelRouter


class IrelandGTMResearcher(BaseAgent):
    """Specialized agent for Ireland GTM research."""

    def __init__(self, router: ModelRouter):
        super().__init__(router, "Ireland GTM Researcher", "researcher")
        self.ireland_market = {
            "country": "Ireland",
            "region": "EMEA",
            "currency": "EUR",
            "language": "English",
            "tech_hub": "Dublin",
            "major_tech_companies": [
                "Northwind Robotics", "Acme Analytics", "Lumenfield",
                "Harborline Systems", "Pinetop Mills", "Brightmill",
                "Oakreach", "Copperlane", "Westmere Labs", "Kitewell",
            ],
            "ai_startups": [
                "Nimbus Ledger", "Quill Circuit", "Marrowline", "Sable Current",
                "Brack and Co", "Lowridge", "Vellum Path", "Fieldstone Labs",
            ],
            # Size of the PROVISIONAL roster in orchestrator.ireland_ai_act.
            # This is a count of an unverified research list, NOT the number of
            # Irish AI Act designated authorities, which is not a known fact.
            "competent_authorities": len(IrelandAIActTracker.AUTHORITIES),
            "competent_authorities_status": (
                "provisional — unverified roster of real Irish public bodies; "
                "no entry confirmed as an Art 70 designated authority"
            ),
            "ai_startups_status": "demo fixture — unverified, not a market claim",
            "data_status": (
                "SIMULATED FIXTURE — not live research, not a sourced market "
                "estimate, and not legal advice"
            ),
            "ai_office": "European AI Office (EU-level GPAI oversight)",
            "regulatory_framework": "EU AI Act",
        }

    async def run(self, input_data: Dict) -> Dict:
        """Run Ireland GTM research."""
        query = input_data.get("query", "AI compliance tools market")

        # Simulate research
        await asyncio.sleep(0.1)

        return {
            "query": query,
            "market": self.ireland_market,
            "findings": {
                "market_size": "€2.1B AI market in Ireland (2026)",
                "market_size_status": "UNVERIFIED fixture figure — no cited source",
                "growth_rate": "23% YoY",
                "growth_rate_status": "UNVERIFIED fixture figure — no cited source",
                "key_verticals": ["FinTech", "MedTech", "AgTech", "Enterprise SaaS"],
                "compliance_demand": (
                    "High - EU AI Act Article 50 transparency obligations are "
                    "listed as applying from 2026-08-02; UNVERIFIED and requires "
                    "qualified counsel review before any customer-facing use"
                ),
            },
            "confidence": 0.85,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


class IrelandAEOutbound(BaseAgent):
    """Agent for Ireland Account Executive outbound."""

    def __init__(self, router: ModelRouter):
        super().__init__(router, "Ireland AE Outbound", "outbound")

    async def run(self, input_data: Dict) -> Dict:
        """Generate outbound sequence for Ireland AE."""
        account = input_data.get("account", {})
        persona = input_data.get("persona", "CTO")

        await asyncio.sleep(0.1)

        return {
            "account": account,
            "persona": persona,
            "sequence": [
                {"day": 1, "channel": "email", "type": "personalized_intro"},
                {"day": 3, "channel": "linkedin", "type": "connection_request"},
                {"day": 5, "channel": "email", "type": "value_add_content"},
                {"day": 7, "channel": "phone", "type": "cold_call"},
                {"day": 10, "channel": "linkedin", "type": "engagement"},
                {"day": 14, "channel": "email", "type": "breakup"},
            ],
            "confidence": 0.78,
        }
