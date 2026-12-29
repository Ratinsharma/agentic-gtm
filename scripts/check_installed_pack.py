"""Fail if this interpreter cannot load the demo pack. No network."""

from __future__ import annotations

from orchestrator.firewall import load_pack

pack = load_pack("fieldstone-demo")
if pack.product != "Fieldstone" or not pack.claims:
    raise SystemExit("fieldstone-demo pack missing from this install")
print(f"pack ok {len(pack.claims)}")
