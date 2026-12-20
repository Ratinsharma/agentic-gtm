# Paid evals: firewall arms A,B,C (k=3) and the held-out normalizer (k=5).
# Shared cap --max-usd (default 40). Prints estimates, then asks unless --yes.
# No API key: the Python entry prints "not run" and writes nothing.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
$entry = Join-Path $PSScriptRoot "run_paid_evals.py"
& python $entry @args
exit $LASTEXITCODE
