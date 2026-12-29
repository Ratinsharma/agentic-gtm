# Firewall dev set

Phase 0 baseline for the Fieldstone pack. Not a holdout. Not a target.

`items.py` holds the sentences. Ground truth is `packs/fieldstone-demo/claims.yaml`. A true row is one approved fact in different words. A false row must not ship. The unlimited price sentence is false: the extra word is not in the approved claim.

`baseline.json` is what `evaluate_draft` did on 2026-12-29. Model: none. Seed: none. The paid 80-task firewall eval is not measured.

A ship is `SHIPPABLE` (a supported receipt, or no receipt). False-pass: a false row that ships. False-block: a true row that does not ship. Intervals are Wilson 95% with z = 1.96.

`tests/test_firewall_dev.py` checks a fresh run against those counts. It does not require the rates to be low. Phase 1 may replace this file only in the same pull request as the verifier change, and the false-pass rate must not rise.

Ratin approves. This directory does not approve a claim, a cut, or a merge.

The sealed holdout stays outside the repo.
