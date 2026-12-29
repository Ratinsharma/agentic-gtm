"""Pytest bootstrap: put the repo root on sys.path so `orchestrator`/`workflows` import."""
import os
import sys
from pathlib import Path

import pytest

# The otel extra prints spans to stderr when it is installed. Tests inject a
# tracer when they want spans. Leave the console exporter off here.
os.environ["AGTM_OTEL"] = "0"

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


@pytest.fixture(autouse=True)
def _rules_path_unless_a_test_opts_out(monkeypatch: pytest.MonkeyPatch) -> None:
    """The shipped checker loads a local model. Verdict tests stay on the rules path.

    A test that wants the real loader deletes ``AGTM_NLI_DISABLE`` itself.
    """

    monkeypatch.setenv("AGTM_NLI_DISABLE", "1")
