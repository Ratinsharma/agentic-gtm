# Firewall dev set

Phase 0 baseline for the Fieldstone pack. Not a holdout. Not a target.

`items.py` holds the pack sentences in `ROWS`. Ground truth is `packs/fieldstone-demo/claims.yaml`. A true row is one approved fact in different words. A false row must not ship. The unlimited price sentence is false: the extra word is not in the approved claim.

`dev-t083`, `dev-t085`, and `dev-t086` are false rows in category `added_direction`. Each adds a direction (`receives ... from`, `to`, `from ... into`) that the approved CRM claim does not state. `dev-f107` was removed. The same "5 users only" sentence stays locked as unsupported in `tests/test_firewall_verify.py`. `dev-t103`, `dev-t104`, and `dev-t105` replace the three true rows that moved.

`RESEARCH_ROWS` is a separate lane. Each row passes one research fact into `evaluate_draft`. Pack rates do not include these rows. A good quote is a true sentence. A poisoned page is not evidence even when `injection_flagged` is false and the quote slice is clean. An injection-flagged quote is not evidence. A wrong entity is unsupported. An altered number or a negated quote is contradicted. Claim expiry is not scored here.

`baseline.json` is what `evaluate_draft` did on 2026-12-29. Model: none. Seed: none. The paid 80-task firewall eval is not measured. The `research` object is the research-quote lane only.

A ship is `SHIPPABLE` (a supported receipt, or no receipt). False-pass: a false row that ships. False-block: a true row that does not ship. Intervals are Wilson 95% with z = 1.96.

`tests/test_firewall_dev.py` checks a fresh run against those counts, pack and research separately. It does not require the rates to be low. Phase 1 may replace this file only in the same pull request as the verifier change, and the false-pass rate must not rise. Claim expiry is Phase 1 scope. This directory does not change the verifier or the claim format.

Ratin approves. This directory does not approve a claim, a cut, or a merge.

The sealed holdout stays outside the repo.
