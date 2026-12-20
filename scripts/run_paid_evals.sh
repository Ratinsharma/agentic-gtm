#!/usr/bin/env bash
# Paid evals: firewall arms A,B,C (k=3) and the held-out normalizer (k=5).
# Shared cap --max-usd (default 40). Prints estimates, then asks unless --yes.
# No API key: the Python entry prints "not run" and writes nothing.
set -euo pipefail
cd "$(dirname "$0")/.."
exec python scripts/run_paid_evals.py "$@"
