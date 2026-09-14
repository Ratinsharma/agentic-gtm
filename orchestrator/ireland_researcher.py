"""Ireland-specific GTM research agent for agentic-gtm."""
import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from orchestrator.agents import BaseAgent
from orchestrator.models import ModelRouter


class IrelandGTMResearcher(BaseAgent):
    """Specialized agent for Ireland GTM research."""
    
    def __init__(self, router: ModelRouter):
        super().__init__("ireland_researcher", router)
        self.ireland_market = {
            "country": "Ireland",
            "region": "EMEA",
            "currency": "EUR",
            "language": "English",
            "tech_hub": "Dublin",
            "major_tech_companies": [
                "Google", "Meta", "Apple", "Microsoft", "Amazon",
                "LinkedIn", "Twitter", "Dropbox", "Stripe", "HubSpot"
            ],
            "ai_startups": [
                "AdaGPT", "Cortical.io", "Narrative Science", "Aylien",
                "Boxever", "Swrve", "Logentries", "Intercom"
            ],
            "competent_authorities": 15,
            "ai_office": "AI Office of Ireland",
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
                "growth_rate": "23% YoY",
                "key_verticals": ["FinTech", "MedTech", "AgTech", "Enterprise SaaS"],
                "compliance_demand": "High - EU AI Act Article 50 active since Aug 2026",
            },
            "confidence": 0.85,
            "timestamp": datetime.utcnow().isoformat(),
        }


class IrelandAEOutbound(BaseAgent):
    """Agent for Ireland Account Executive outbound."""
    
    def __init__(self, router: ModelRouter):
        super().__init__("ireland_ae_outbound", router)
    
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
