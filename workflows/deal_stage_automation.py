"""Deal stage automation — automated stage transitions based on signals."""
import json
from datetime import datetime
from pathlib import Path
from typing import Optional


class DealStageAutomator:
    """Automatically transition deal stages based on signals and triggers."""
    
    STAGES = [
        "identified",
        "researched",
        "connected",
        "messaged",
        "replied",
        "call_booked",
        "call_completed",
        "opportunity",
        "proposal",
        "negotiation",
        "closed_won",
        "closed_lost",
    ]
    
    # Signals that trigger automatic stage transitions
    TRANSITION_RULES = {
        "identified": {
            "next": "researched",
            "trigger": "research_complete",
            "auto_actions": ["enrich_contact_data", "find_mutual_connections"]
        },
        "researched": {
            "next": "connected",
            "trigger": "connection_accepted",
            "auto_actions": ["send_value_add_message"]
        },
        "connected": {
            "next": "messaged",
            "trigger": "first_message_sent",
            "auto_actions": ["schedule_follow_up"]
        },
        "messaged": {
            "next": "replied",
            "trigger": "positive_reply",
            "auto_actions": ["book_meeting"]
        },
        "replied": {
            "next": "call_booked",
            "trigger": "meeting_booked",
            "auto_actions": ["send_pre_call_brief"]
        },
        "call_booked": {
            "next": "call_completed",
            "trigger": "call_completed",
            "auto_actions": ["send_follow_up_email", "update_crm"]
        },
        "call_completed": {
            "next": "opportunity",
            "trigger": "positive_call",
            "auto_actions": ["create_opportunity", "send_proposal"]
        },
        "opportunity": {
            "next": "proposal",
            "trigger": "proposal_sent",
            "auto_actions": ["schedule_check_in"]
        },
        "proposal": {
            "next": "negotiation",
            "trigger": "negotiation_started",
            "auto_actions": ["prepare_objection_handlers"]
        },
        "negotiation": {
            "next": "closed_won",
            "trigger": "verbal_commit",
            "auto_actions": ["send_contract", "schedule_onboarding"]
        },
    }
    
    def __init__(self, data_dir: str = "data/deals"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.deals = {}
    
    def create_deal(self, company: str, contact: str, source: str = "ai_swarm") -> dict:
        """Create a new deal in the pipeline."""
        deal_id = f"deal_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        deal = {
            "id": deal_id,
            "company": company,
            "contact": contact,
            "stage": "identified",
            "source": source,
            "value": 0,
            "probability": 0,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "history": [],
            "next_actions": self.TRANSITION_RULES["identified"]["auto_actions"],
        }
        
        self.deals[deal_id] = deal
        return deal
    
    def transition(self, deal_id: str, trigger: str, notes: str = "") -> Optional[dict]:
        """Transition a deal to the next stage based on a trigger."""
        deal = self.deals.get(deal_id)
        if not deal:
            return None
        
        current_stage = deal["stage"]
        rules = self.TRANSITION_RULES.get(current_stage)
        
        if not rules:
            return deal
        
        if trigger != rules["trigger"]:
            return deal
        
        # Perform transition
        old_stage = deal["stage"]
        deal["stage"] = rules["next"]
        deal["updated_at"] = datetime.now().isoformat()
        deal["next_actions"] = self.TRANSITION_RULES.get(rules["next"], {}).get("auto_actions", [])
        
        # Add to history
        deal["history"].append({
            "from": old_stage,
            "to": rules["next"],
            "trigger": trigger,
            "notes": notes,
            "timestamp": datetime.now().isoformat(),
        })
        
        return deal
    
    def get_pipeline(self) -> dict:
        """Get all deals grouped by stage."""
        pipeline = {stage: [] for stage in self.STAGES}
        
        for deal in self.deals.values():
            stage = deal["stage"]
            if stage in pipeline:
                pipeline[stage].append(deal)
        
        return pipeline
    
    def get_forecast(self) -> dict:
        """Get weighted pipeline forecast."""
        pipeline = self.get_pipeline()
        
        stage_probabilities = {
            "identified": 5,
            "researched": 10,
            "connected": 15,
            "messaged": 20,
            "replied": 30,
            "call_booked": 40,
            "call_completed": 50,
            "opportunity": 60,
            "proposal": 70,
            "negotiation": 80,
            "closed_won": 100,
            "closed_lost": 0,
        }
        
        total_value = 0
        weighted_value = 0
        
        for stage, deals in pipeline.items():
            prob = stage_probabilities.get(stage, 0)
            for deal in deals:
                value = deal.get("value", 0)
                total_value += value
                weighted_value += value * (prob / 100)
        
        return {
            "total_pipeline": total_value,
            "weighted_forecast": weighted_value,
            "deal_count": sum(len(d) for d in pipeline.values()),
            "by_stage": {s: len(d) for s, d in pipeline.items() if d},
        }
