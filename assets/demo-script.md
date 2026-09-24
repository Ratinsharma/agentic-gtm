# Recording an Objection Copilot Demo

There is no demo GIF committed to this repo. The current product demo is the private web app, not the historical terminal swarm.

## Product demo

Start the app locally:

```bash
pip install -e ".[dev]"
cp .env.example .env
# Set PILOT_ACCESS_CODE, SESSION_SECRET, and PILOT_EMAILS first.
agentic-gtm-copilot
```

Open `http://127.0.0.1:8080`, sign in, and use this synthetic objection:

```text
How do we know this AI system is not high-risk?
```

Record the following flow:

1. Paste the objection.
2. Show the `2.1` classification and the spoken response.
3. Open **Evidence and source**.
4. Show the discovery question and next step.
5. Copy the written follow-up.
6. Submit a short feedback rating.

Do not use a real customer name, email address, phone number, contract term, or confidential opportunity in a recording.

## Optional terminal recording

The historical research swarm is still available for an internal technical demo:

```bash
python -m orchestrator.run_swarm "your research prompt"
```

It requires a configured provider key and is not the product demo. Do not present terminal output as verified legal or commercial evidence.

## Recording tools

For a browser recording, use a local screen recorder or an approved browser-capture tool. Keep the recording under 90 seconds, use synthetic data, and show the web workflow rather than a terminal-only proof.

For the optional terminal demo:

```bash
asciinema rec demo.cast
agg --cols 100 --rows 24 --speed 1 demo.cast demo.gif
```

Keep any committed GIF under approximately 5 MB.

## Honest limits

- A demo is not a benchmark or a customer outcome.
- The current response comes from versioned provisional objection cards pending counsel review.
- The app does not send messages, update a CRM, or make a legal determination.
- Benchmarks in [`benchmarks/`](../benchmarks/README.md) remain separate from the live product.
