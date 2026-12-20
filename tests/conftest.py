"""Pytest bootstrap: put the repo root on sys.path so `orchestrator`/`workflows` import."""
import os
import sys
from pathlib import Path

# The otel extra prints spans to stderr when it is installed. Tests inject a
# tracer when they want spans. Leave the console exporter off here.
os.environ["AGTM_OTEL"] = "0"

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
