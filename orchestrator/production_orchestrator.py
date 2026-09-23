"""Production pipeline orchestrator for the swarm API (api_server.py) — circuit breakers, retry logic, and agent contracts.

Canonical usage:
- orchestrator/run_swarm.py is canonical for CLI research runs: parallel scout
  waves, SwarmEvaluator quality gates, and per-wave JSON file outputs on disk.
- ProductionOrchestrator (this module) is canonical for programmatic/API runs
  (imported by orchestrator/api_server.py): sequential
  scout→analyst→critic→synthesizer→GTM→evaluator phases over the same agent
  roster, but with per-agent resilience (circuit breakers, retries, timeouts,
  input/output contracts) and in-memory dict results.

Duplication note: this module intentionally re-implements the six pipeline
stages rather than reusing run_swarm internals, because the entry points
differ in failure semantics — run_swarm fails fast, writes per-wave artifacts,
and sys.exit()s on agent errors; this one degrades per-agent and returns
structured error dicts for API responses.
"""
import asyncio
import json
import os
import sys
import time
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from orchestrator.agents import BaseAgent, AgentResult
from orchestrator.config import load_config
from orchestrator.models import ModelRouter


class CircuitState(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:
    """Circuit breaker for agent calls."""
    
    def __init__(self, failure_threshold: int = 3, recovery_timeout: float = 30.0):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.last_failure_time = 0.0
    
    def can_execute(self) -> bool:
        if self.state == CircuitState.CLOSED:
            return True
        if self.state == CircuitState.OPEN:
            if time.time() - self.last_failure_time >= self.recovery_timeout:
                self.state = CircuitState.HALF_OPEN
                return True
            return False
        return True  # HALF_OPEN
    
    def record_success(self):
        self.failure_count = 0
        self.state = CircuitState.CLOSED
    
    def record_failure(self):
        self.failure_count += 1
        self.last_failure_time = time.time()
        if self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN


class AgentContract:
    """Defines input/output contract for an agent."""
    
    def __init__(self, name: str, input_schema: Dict, output_schema: Dict, timeout: float = 60.0):
        self.name = name
        self.input_schema = input_schema
        self.output_schema = output_schema
        self.timeout = timeout
    
    def validate_input(self, data: Dict) -> bool:
        required = self.input_schema.get("required", [])
        return all(k in data for k in required)
    
    def validate_output(self, data: Dict) -> bool:
        required = self.output_schema.get("required", [])
        return all(k in data for k in required)


class ProductionOrchestrator:
    """Production orchestrator with circuit breakers, retry logic, and agent contracts."""
    
    def __init__(self, config_path: Optional[str] = None):
        self.router = ModelRouter(load_config(config_path))
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        self.contracts: Dict[str, AgentContract] = {}
        self.metrics = {
            "total_runs": 0,
            "successful_runs": 0,
            "failed_runs": 0,
            "total_tokens": 0,
            "total_cost": 0.0,
        }
        self._setup_contracts()
    
    def _setup_contracts(self):
        """Register agent contracts keyed by the agent names used at construction."""
        self.contracts["GitHub Scout"] = AgentContract(
            name="GitHub Scout",
            input_schema={"required": ["query", "sources"]},
            output_schema={"required": ["findings", "confidence"]},
            timeout=45.0
        )
        self.contracts["Pattern Analyst"] = AgentContract(
            name="Pattern Analyst",
            input_schema={"required": ["data", "framework"]},
            output_schema={"required": ["insights", "recommendations"]},
            timeout=60.0
        )
        self.contracts["Quality Critic"] = AgentContract(
            name="Quality Critic",
            input_schema={"required": ["analysis", "criteria"]},
            output_schema={"required": ["score", "feedback"]},
            timeout=30.0
        )
        self.contracts["Synthesizer"] = AgentContract(
            name="Synthesizer",
            input_schema={"required": ["analyses", "target_audience"]},
            output_schema={"required": ["summary", "key_points"]},
            timeout=45.0
        )
        self.contracts["GTM Translator"] = AgentContract(
            name="GTM Translator",
            input_schema={"required": ["synthesis", "market"]},
            output_schema={"required": ["strategy", "tactics"]},
            timeout=60.0
        )
        self.contracts["Evaluator"] = AgentContract(
            name="Evaluator",
            input_schema={"required": ["output", "rubric"]},
            output_schema={"required": ["grade", "justification"]},
            timeout=30.0
        )
    
    def get_circuit_breaker(self, agent_name: str) -> CircuitBreaker:
        if agent_name not in self.circuit_breakers:
            self.circuit_breakers[agent_name] = CircuitBreaker()
        return self.circuit_breakers[agent_name]
    
    def _invoke(self, agent: BaseAgent, input_data: Dict) -> Any:
        """Adapt contract input dicts to each agent's run() signature."""
        role = agent.role
        if role == "scout":
            return agent.run(json.dumps(input_data))
        if role == "analyst":
            return agent.run(
                input_data.get("data"),
                input_data.get("framework", ""),
            )
        if role == "critic":
            return agent.run(
                input_data.get("scouts", []),
                input_data.get("analysis"),
                json.dumps(input_data.get("criteria", [])),
            )
        if role == "synthesizer":
            return agent.run(
                input_data.get("scouts", []),
                input_data.get("analyses", []),
                input_data.get("critics", []),
                json.dumps(input_data.get("target_audience", "")),
            )
        if role == "translator":
            return agent.run(
                input_data.get("synthesis"),
                input_data.get("market", ""),
            )
        if role == "evaluator":
            return agent.run(
                input_data.get("output"),
                json.dumps(input_data.get("rubric", [])),
            )
        return agent.run(input_data)

    async def execute_agent(self, agent: BaseAgent, input_data: Dict) -> AgentResult:
        """Execute agent with circuit breaker and retry logic."""
        contract = self.contracts.get(agent.name)
        if contract and not contract.validate_input(input_data):
            return AgentResult(success=False, error=f"Invalid input for {agent.name}")

        cb = self.get_circuit_breaker(agent.name)
        if not cb.can_execute():
            return AgentResult(success=False, error=f"Circuit breaker open for {agent.name}")

        max_retries = 3
        for attempt in range(max_retries):
            try:
                result = await asyncio.wait_for(
                    self._invoke(agent, input_data),
                    timeout=contract.timeout if contract else 60.0
                )
                if isinstance(result, dict) and result.get("error"):
                    cb.record_failure()
                    if attempt == max_retries - 1:
                        self.metrics["failed_runs"] += 1
                        return AgentResult(success=False, error=str(result["error"]))
                    await asyncio.sleep(2 ** attempt)
                    continue
                cb.record_success()
                self.metrics["successful_runs"] += 1
                return AgentResult(
                    success=True,
                    data=result,
                    cost=float(result.get("cost", 0)) if isinstance(result, dict) else 0.0,
                    tokens=int(result.get("tokens", 0)) if isinstance(result, dict) else 0,
                )
            except asyncio.TimeoutError:
                cb.record_failure()
                if attempt == max_retries - 1:
                    self.metrics["failed_runs"] += 1
                    return AgentResult(success=False, error=f"Timeout after {max_retries} retries")
            except Exception as e:
                cb.record_failure()
                if attempt == max_retries - 1:
                    self.metrics["failed_runs"] += 1
                    return AgentResult(success=False, error=str(e))
                await asyncio.sleep(2 ** attempt)  # Exponential backoff

        return AgentResult(success=False, error="Max retries exceeded")
    
    async def run_swarm(self, query: str, market: str = "Ireland") -> Dict[str, Any]:
        """Run the full multi-agent swarm pipeline."""
        self.metrics["total_runs"] += 1
        start_time = time.time()
        
        # Phase 1: Scout
        scout_input = {"query": query, "sources": ["github", "arxiv", "producthunt", "blogs"]}
        scout_result = await self.execute_agent(
            self._create_agent("scout"), scout_input
        )
        
        if not scout_result.success:
            return {"error": f"Scout failed: {scout_result.error}"}
        
        # Phase 2: Analyst
        analyst_input = {"data": scout_result.data, "framework": "porter_five_forces"}
        analyst_result = await self.execute_agent(
            self._create_agent("analyst"), analyst_input
        )
        
        if not analyst_result.success:
            return {"error": f"Analyst failed: {analyst_result.error}"}
        
        # Phase 3: Critic
        critic_input = {
            "scouts": scout_result.data,
            "analysis": analyst_result.data,
            "criteria": ["accuracy", "completeness", "actionability"],
        }
        critic_result = await self.execute_agent(
            self._create_agent("critic"), critic_input
        )
        
        if not critic_result.success:
            return {"error": f"Critic failed: {critic_result.error}"}
        
        # Phase 4: Synthesizer
        synth_input = {
            "scouts": scout_result.data,
            "analyses": [analyst_result.data, critic_result.data],
            "critics": critic_result.data,
            "target_audience": "GTM",
        }
        synth_result = await self.execute_agent(
            self._create_agent("synthesizer"), synth_input
        )
        
        if not synth_result.success:
            return {"error": f"Synthesizer failed: {synth_result.error}"}
        
        # Phase 5: GTM Translator
        gtm_input = {"synthesis": synth_result.data, "market": market}
        gtm_result = await self.execute_agent(
            self._create_agent("gtm"), gtm_input
        )
        
        if not gtm_result.success:
            return {"error": f"GTM failed: {gtm_result.error}"}
        
        # Phase 6: Evaluator
        eval_input = {"output": gtm_result.data, "rubric": ["clarity", "specificity", "actionability", "market_fit"]}
        eval_result = await self.execute_agent(
            self._create_agent("evaluator"), eval_input
        )

        if not eval_result.success:
            return {"error": f"Evaluator failed: {eval_result.error}"}

        elapsed = time.time() - start_time

        return {
            "query": query,
            "market": market,
            "elapsed_seconds": elapsed,
            "scout": scout_result.data,
            "analyst": analyst_result.data,
            "critic": critic_result.data,
            "synthesizer": synth_result.data,
            "gtm": gtm_result.data,
            "evaluator": eval_result.data,
            "metrics": self.metrics.copy()
        }
    
    def _create_agent(self, name: str) -> BaseAgent:
        """Create an agent by name."""
        from orchestrator.agents import (
            GitHubScout, arXivScout, ProductHuntScout, BlogScout,
            PatternAnalyst, GapAnalyst, QualityCritic, CommercialCritic,
            Synthesizer, GTMTranslator, Evaluator
        )
        agents: dict[str, type[Any]] = {
            "scout": GitHubScout,
            "analyst": PatternAnalyst,
            "critic": QualityCritic,
            "synthesizer": Synthesizer,
            "gtm": GTMTranslator,
            "evaluator": Evaluator,
        }
        agent_class = agents.get(name, GitHubScout)
        return agent_class(self.router)

    async def close(self) -> None:
        """Release resources held by the orchestrator (model router HTTP client)."""
        router = getattr(self, "router", None)
        close = getattr(router, "close", None)
        if callable(close):
            await close()


async def main():
    """Run the production orchestrator."""
    orchestrator = ProductionOrchestrator()
    
    # Run a sample swarm
    result = await orchestrator.run_swarm(
        query="EU AI Act compliance tools for Irish enterprises",
        market="Ireland"
    )
    
    print(json.dumps(result, indent=2, default=str))
    return result


if __name__ == "__main__":
    asyncio.run(main())
