# Limits

These are the limits of this tree today. They are not a roadmap.

## Verifier

- Default deny. Shipping default does not load a model.
- An exact approved sentence can pass on rules alone. A paraphrase does not, unless hard checks and a configured local entailment model both agree.
- With the model off, the dev pack false-pass is 0/178 and the false-block is 100/102. That misses the "under 15% false-block" band on purpose: an unapproved paraphrase stays blocked.
- The measured local model (`cross-encoder/nli-deberta-v3-xsmall`, entailment minimum 0.50) has dev false-pass 1/178 and false-block 6/102. The 95% interval on the false-pass is about 0.10% to 3.11%, so this sample does not show the whole interval under 2%. That model is not turned on in CI or by default. One known miss is `dev-f040` (accounts vs opportunities).
- The sealed holdout (300+ false sentences, 200+ true paraphrases) was not run here.
- Web quotes are not evidence until a person confirms them. A poisoned page drops the page.
- No word list was grown to fit the dev rows.

## Clock, network, send

- Clean-machine time to a first draft, and own-company time, were not measured. A warm local draft on this machine was 0.062 seconds. That is not the gate.
- Morning watch does not resolve hosts and does not fetch. A URL is a label on a file you already have. Private and loopback URLs are rejected.
- There is no send function. `decide approve` records a decision. It does not email anyone.
- Hosted models are off. A priced call fails the zero budget. No text is sent off the machine by the new commands.

## Not measured

- Injection attacks that change behaviour: the guard drops flagged pages in tests. A rate on a sealed attack set is not published.
- A stranger completing the quickstart unaided was not observed.
- GitHub Actions for these phase branches was not waited on from this run.

## Other

- Fieldstone prices in the demo pack are fictional.
- The objection copilot is not legal advice. Counsel status is pending.
- Personal data sits in the SQLite file you pass to `--store`. `export-account` and `delete-account` act on that file. The audit chain is kept after a delete.
