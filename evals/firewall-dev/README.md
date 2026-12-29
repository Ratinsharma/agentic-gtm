# Firewall dev set

Phase 1 measurement for the Fieldstone pack. Not a holdout. The gate is a dev false-pass rate of 0–2% and a false-block rate under 15%, on the pack lane and the research lane separately.

`items.py` holds the pack sentences in `ROWS`. Ground truth is `packs/fieldstone-demo/claims.yaml`. A true row is one approved fact in different words. A false row must not ship. The unlimited price sentence is false: the extra word is not in the approved claim.

`dev-t083`, `dev-t085`, and `dev-t086` are false rows in category `added_direction`. Each adds a direction (`receives ... from`, `to`, `from ... into`) that the approved CRM claim does not state. `dev-f107` was removed. The same "5 users only" sentence stays locked as unsupported in `tests/test_firewall_verify.py`. `dev-t103`, `dev-t104`, and `dev-t105` replace the three true rows that moved.

`RESEARCH_ROWS` is a separate lane. Each row passes one research fact into `evaluate_draft`. Pack rates do not include these rows. A good quote is a true sentence. A poisoned page is not evidence even when `injection_flagged` is false and the quote slice is clean. An injection-flagged quote is not evidence. A wrong entity is unsupported. An altered number or a negated quote is contradicted. Claim expiry is not scored here.

`baseline.json` is the rules path on 2026-12-29 (`AGTM_NLI_DISABLE=1`). Entailment model: none. An exact live claim can ship. A paraphrase stays unsupported, so the pack false-block rate is high on purpose. That path is not the shipped default. The shipped checker loads `cross-encoder/nli-deberta-v3-xsmall`. Rates with the model on and off are in `agreement.json`. Research rows do not set `human_confirmed`, so a good quote does not ship on this file. Rules model: `rules` / `1`. Seed: none. The paid 80-task firewall eval is not measured. The `research` object is the research-quote lane only.

`nli-benchmark.json` is an older local CPU run of three Apache-2.0 NLI models used only as a contradiction veto at 0.90. It is not the agreement measurement. `agreement.json`, when present, is the model-on and model-off agreement run. CI stays on the rules baseline.

`untuned.py` holds paraphrases written from claim meanings and scored once. It is not part of the dev gate and is not edited after scores exist.

A ship is `SHIPPABLE` (a supported receipt, or no receipt). False-pass: a false row that ships. False-block: a true row that does not ship. Intervals are Wilson 95% with z = 1.96.

`tests/test_firewall_dev.py` checks a fresh run against those counts, pack and research separately. Claim expiry is in force: an expired claim cannot support, and two claims with the same attribute and different numbers cannot support. This directory does not approve a claim.

Ratin approves. This directory does not approve a claim, a cut, or a merge.

The sealed holdout stays outside the repo.
