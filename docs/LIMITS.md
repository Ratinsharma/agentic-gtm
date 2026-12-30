# Limits

These are the limits of this tree today. They are not a roadmap.

## Verifier

- Default deny. The shipped checker loads `cross-encoder/nli-deberta-v3-xsmall` at entailment min 0.80. A paraphrase ships only when hard checks and that model both agree. Exact live claim text still ships on rules alone.
- `AGTM_NLI_DISABLE=1` is the model-off path. It is not the default: false-pass 0/178, false-block 100/102. That blocks almost every true pack row. A paraphrase still does not ship on rules alone.
- Rules can pass a scheduling question, a reply ask, a no-product aside, an honest limit that does not deny a live claim, an expired-offer record, arithmetic on live claim numbers, several live claims in one sentence, a subject line, a P.S., a named sign-off, and a job title. A product claim inside those lines is still checked. A sentence that drops a limiting condition (plan, tier, period, day type, site, pilot, one site, target, or minimum) stays blocked even when the model says entailment. See [CLAIM-FIREWALL.md](CLAIM-FIREWALL.md). "free of a licence fee" still needs the model.
- On the practice emails (not in this repo; a different product will be the score): model on, 60/63 pass rows with no product claim ship and 17/69 true product sentences stay blocked. Four of those blocks drop a limiter: "€390" with no per-site monthly rate, and three pilot lines that drop "one site". Model off, the same 60/63 ship and 48/69 true product sentences stay blocked. All 9 block-labelled rows stay blocked either way. The model-off product rate misses 20% on purpose.
- With the shipped model on, dev false-pass is 1/178 and false-block is 9/102. One known miss is `dev-f040` (accounts vs opportunities). The 0.50 row is the recorded pick, not the gate: false-pass 1/178, false-block 6/102.
- If the model is not on disk, a paraphrase stays blocked and the reason names this command: `pip install -e ".[nli]" && python -c "from huggingface_hub import snapshot_download; snapshot_download('cross-encoder/nli-deberta-v3-xsmall', revision='a150876415327c80daeff35ca6f68f5ed8cf5c24')"`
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
- GitHub Actions is not a product rate in this file.

## Other

- Fieldstone prices in the demo pack are fictional.
- The objection copilot is not legal advice. Counsel status is pending.
- Personal data sits in the SQLite file you pass to `--store`. `export-account` and `delete-account` act on that file. The audit chain is kept after a delete.
