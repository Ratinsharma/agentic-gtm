"""Deal stage automation — automated stage transitions based on signals."""
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional


class UnknownTriggerError(ValueError):
    """Raised when a transition trigger is not a recognized signal."""


class DealStageAutomator:
    """Automatically transition deal stages based on signals and triggers.

    Deals persist as one JSON file per deal inside ``data_dir`` (the
    ``integrations/sequencer.py`` deal shape) and are reloaded on startup.
    The ``any_stage`` catch-all rule is a loss path: every active
    (non-terminal) stage can be moved to ``closed_lost`` by ``deal_lost``.
    """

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
    TRANSITION_RULES: dict[str, dict[str, Any]] = {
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
        "any_stage": {
            "next": "closed_lost",
            "trigger": "deal_lost",
            "auto_actions": ["log_loss_reason", "schedule_win_back"],
        },
    }

    DEFAULT_DEAL_VALUE = 10000

    def __init__(self, data_dir: str = "data/deals"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.deals: dict[str, dict] = {}
        self._load_deals()

    def _deal_path(self, deal_id: str) -> Path:
        return self.data_dir / f"{deal_id}.json"

    def _persist(self, deal: dict) -> None:
        """Write one JSON file per deal so sequencer.load_deals can pick it up."""
        self._deal_path(deal["id"]).write_text(
            json.dumps(deal, indent=2), encoding="utf-8"
        )

    def _load_deals(self) -> None:
        """Load previously persisted deals from data_dir, if any."""
        for path in sorted(self.data_dir.glob("*.json")):
            try:
                deal = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(deal, dict) and deal.get("id"):
                self.deals[deal["id"]] = deal

    def _next_deal_id(self) -> str:
        stamp = datetime.now().strftime("%Y%m%d%H%M%S")
        deal_id = f"deal_{stamp}"
        while deal_id in self.deals:
            stamp = f"{int(stamp) + 1:014d}"
            deal_id = f"deal_{stamp}"
        return deal_id

    def create_deal(self, company: str, contact: str, source: str = "ai_swarm") -> dict:
        """Create a new deal in the pipeline."""
        deal_id = self._next_deal_id()

        deal = {
            "id": deal_id,
            "company": company,
            "contact": contact,
            "stage": "identified",
            "source": source,
            "value": 0,
            "close_date": None,
            "probability": 0,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "history": [],
            "next_actions": self.TRANSITION_RULES["identified"]["auto_actions"],
        }

        self.deals[deal_id] = deal
        self._persist(deal)
        return deal

    def transition(self, deal_id: str, trigger: str, notes: str = "") -> Optional[dict]:
        """Transition a deal to the next stage based on a trigger.

        Unknown triggers raise UnknownTriggerError (a ValueError). Valid
        triggers on the wrong stage, and any trigger on a terminal stage
        (closed_won / closed_lost), remain silent no-ops.
        """
        deal = self.deals.get(deal_id)
        if not deal:
            return None

        known_triggers = {
            rule["trigger"] for rule in self.TRANSITION_RULES.values()
        }
        if trigger not in known_triggers:
            raise UnknownTriggerError(f"Unknown trigger: {trigger!r}")

        current_stage = deal["stage"]
        rules = self.TRANSITION_RULES.get(current_stage)
        if rules is None:
            return deal

        loss_rule = self.TRANSITION_RULES["any_stage"]
        if trigger == rules["trigger"]:
            next_stage = rules["next"]
        elif trigger == loss_rule["trigger"]:
            next_stage = loss_rule["next"]
        else:
            return deal

        # Perform transition
        old_stage = deal["stage"]
        deal["stage"] = next_stage
        deal["updated_at"] = datetime.now().isoformat()
        deal["next_actions"] = self.TRANSITION_RULES.get(next_stage, {}).get(
            "auto_actions", []
        )

        # Add to history
        deal["history"].append({
            "from": old_stage,
            "to": next_stage,
            "trigger": trigger,
            "notes": notes,
            "timestamp": datetime.now().isoformat(),
        })

        self._persist(deal)
        return deal

    def set_value(self, deal_id: str, value: float) -> Optional[dict]:
        """Set the canonical deal value used by forecasting and CRM sync."""
        deal = self.deals.get(deal_id)
        if not deal:
            return None
        deal["value"] = value
        deal["updated_at"] = datetime.now().isoformat()
        self._persist(deal)
        return deal

    def set_close_date(self, deal_id: str, close_date: str | date) -> Optional[dict]:
        """Set the canonical ISO close date used by CRM sync."""
        deal = self.deals.get(deal_id)
        if not deal:
            return None
        if isinstance(close_date, datetime):
            normalized_date = close_date.date().isoformat()
        elif isinstance(close_date, date):
            normalized_date = close_date.isoformat()
        else:
            normalized_date = date.fromisoformat(close_date).isoformat()
        deal["close_date"] = normalized_date
        deal["updated_at"] = datetime.now().isoformat()
        self._persist(deal)
        return deal

    def get_pipeline(self) -> dict:
        """Get all deals grouped by stage."""
        pipeline: dict[str, list] = {stage: [] for stage in self.STAGES}

        for deal in self.deals.values():
            stage = deal["stage"]
            if stage in pipeline:
                pipeline[stage].append(deal)

        return pipeline

    def get_forecast(self) -> dict:
        """Get weighted pipeline forecast.

        Deals whose value has not been set (via set_value) are estimated at
        DEFAULT_DEAL_VALUE so the forecast is never silently zero.
        """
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

        total_value: float = 0
        weighted_value: float = 0

        for stage, deals in pipeline.items():
            prob = stage_probabilities.get(stage, 0)
            for deal in deals:
                value = deal.get("value") or self.DEFAULT_DEAL_VALUE
                total_value += value
                weighted_value += value * (prob / 100)

        return {
            "total_pipeline": total_value,
            "weighted_forecast": weighted_value,
            "deal_count": sum(len(d) for d in pipeline.values()),
            "by_stage": {s: len(d) for s, d in pipeline.items() if d},
        }
