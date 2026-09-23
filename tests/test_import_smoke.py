"""Boot smoke tests: every wave-1 entry-point module must import cleanly."""


def test_import_orchestrator_package():
    import orchestrator

    assert hasattr(orchestrator, "GitHubScout")
    assert hasattr(orchestrator, "ModelRouter")
    assert hasattr(orchestrator, "load_config")


def test_import_orchestrator_agents():
    from orchestrator.agents import AgentResult, GitHubScout

    assert GitHubScout.__name__ == "GitHubScout"
    result = AgentResult(success=True)
    assert result.success is True
    assert result.error is None


def test_import_orchestrator_models():
    from orchestrator.models import MissingAPIKeyError, ModelRouter

    assert issubclass(MissingAPIKeyError, Exception)
    assert "groq" in ModelRouter.PROVIDERS
    assert ModelRouter.PROVIDERS["groq"]["api_key_env"] == "GROQ_API_KEY"


def test_import_orchestrator_config():
    from orchestrator import config

    assert callable(config.load_config)
    assert callable(config.get_api_key)
    cfg = config.load_config()
    assert "models" in cfg


def test_import_production_orchestrator():
    from orchestrator.production_orchestrator import ProductionOrchestrator

    assert ProductionOrchestrator.__name__ == "ProductionOrchestrator"


def test_import_api_server():
    from orchestrator.api_server import SwarmAPIServer

    assert SwarmAPIServer.__name__ == "SwarmAPIServer"


def test_import_run_swarm():
    from orchestrator import run_swarm

    assert callable(run_swarm.run_swarm)


def test_import_orchestrator_subpackages():
    import orchestrator.benchmarks
    import orchestrator.monitoring
    import orchestrator.workflows

    assert orchestrator.monitoring.__name__ == "orchestrator.monitoring"
    assert orchestrator.workflows.__name__ == "orchestrator.workflows"
    assert orchestrator.benchmarks.__name__ == "orchestrator.benchmarks"


def test_import_root_subpackages():
    import benchmarks
    import workflows

    assert workflows.__name__ == "workflows"
    assert benchmarks.__name__ == "benchmarks"
