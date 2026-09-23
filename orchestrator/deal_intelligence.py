"""SIMULATED demo module — hand-fed signals, not live signal ingestion.

DealIntelligence scores accounts only from AccountSignal objects added
manually via add_signal(); it has no live data sources (no hiring/funding/
intent ingestion). The __main__ block uses hardcoded demo signals (Intercom,
Shopify). The scoring math (multi-signal + recency bonuses) is real; the
inputs are fixtures.
"""
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


@dataclass
class AccountSignal:
    """A signal from a target account."""
    account_name: str
    signal_type: str  # hiring, funding, expansion, tech_stack, intent
    strength: float  # 0.0 to 1.0
    source: str
    details: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class DealIntelligence:
    """Research and score target accounts for sales."""
    
    def __init__(self):
        self.signals: list[AccountSignal] = []
    
    def add_signal(self, signal: AccountSignal):
        """Add an account signal."""
        self.signals.append(signal)
    
    def get_account_score(self, account_name: str) -> dict:
        """Score an account based on signals."""
        account_signals = [s for s in self.signals if s.account_name == account_name]
        
        if not account_signals:
            return {"account": account_name, "score": 0, "signals": 0}
        
        avg_strength = sum(s.strength for s in account_signals) / len(account_signals)
        signal_types = set(s.signal_type for s in account_signals)
        
        # Multi-signal bonus
        type_bonus = min(len(signal_types) * 0.1, 0.3)
        
        # Recency bonus
        recent_signals = [s for s in account_signals if (datetime.now(timezone.utc) - s.timestamp).days < 30]
        recency_bonus = min(len(recent_signals) * 0.05, 0.2)
        
        score = min(avg_strength + type_bonus + recency_bonus, 1.0)
        
        return {
            "account": account_name,
            "score": round(score, 2),
            "signals": len(account_signals),
            "signal_types": list(signal_types),
            "recent_signals": len(recent_signals)
        }
    
    def get_top_accounts(self, limit: int = 10) -> list:
        """Get top scored accounts."""
        accounts = set(s.account_name for s in self.signals)
        scores = [self.get_account_score(acc) for acc in accounts]
        scores.sort(key=lambda x: x["score"], reverse=True)
        return scores[:limit]
    
    def get_signals_by_type(self, signal_type: str) -> list:
        """Get signals by type."""
        return [s for s in self.signals if s.signal_type == signal_type]


if __name__ == "__main__":
    intel = DealIntelligence()
    
    # Add some signals
    intel.add_signal(AccountSignal(
        account_name="Intercom",
        signal_type="hiring",
        strength=0.8,
        source="LinkedIn",
        details="Hiring 5 AEs for Dublin office"
    ))
    
    intel.add_signal(AccountSignal(
        account_name="Intercom",
        signal_type="expansion",
        strength=0.9,
        source="Press Release",
        details="Expanding EMEA sales team"
    ))
    
    intel.add_signal(AccountSignal(
        account_name="Shopify",
        signal_type="tech_stack",
        strength=0.6,
        source="G2",
        details="Using AI sales tools"
    ))
    
    print("Top Accounts:")
    for acc in intel.get_top_accounts():
        print(f"  {acc['account']}: {acc['score']} ({acc['signals']} signals)")
