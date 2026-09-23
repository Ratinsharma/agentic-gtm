# Recording a Terminal Demo GIF

There is **no demo GIF committed to this repo**. This file is instructions only — if you want to show the research swarm in action, record it yourself using one of the two tools below.

## The command to reproduce

The demo run shown in any recording is the standard quick-start command:

```bash
python -m orchestrator.run_swarm "your research prompt"
```

or, equivalently:

```bash
agentic-gtm-swarm "your research prompt"
```

It requires a `.env` file with at least one provider key (`GROQ_API_KEY`, `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, or `OPENROUTER_API_KEY`) and an installed package (`pip install -e .`). See the [README Quick Start](../README.md#quick-start) for setup.

## Option 1: asciinema + agg

Record the terminal session, then convert the cast to a GIF.

```bash
# 1. Record a terminal session to a cast file
asciinema rec demo.cast

# 2. Convert the cast to a GIF (limit to ~10 seconds of the interesting part)
agg --cols 100 --rows 24 --speed 1 demo.cast demo.gif
```

- `agg` is the official asciinema GIF renderer: https://github.com/asciinema/agg
- Trim the recording so the GIF stays small — the scout → analyst → critic → synthesizer → GTM translator → evaluator pipeline prints stage-by-stage output, so a short slice is usually enough.

## Option 2: vhs

Write a `.tape` file describing the session, then render the GIF directly.

```bash
# demo.tape
Output demo.gif
Set FontSize 20
Set Width 1000
Set Height 500
Type "python -m orchestrator.run_swarm \"summarize the EU AI Act objection playbook\""
Enter
Sleep 10s
```

```bash
vhs demo.tape
```

- `vhs` is a scriptable terminal recorder by Charm: https://github.com/charmbracelet/vhs
- Adjust `Sleep` to match how long the swarm takes with your provider and prompt; keep the final GIF under ~5 MB so it renders well on GitHub.

## Honest limits

- The GIF captures one run with one provider and one prompt — it is a demo, not a benchmark. Benchmarks in [`benchmarks/`](../benchmarks/README.md) are designed but not yet run.
- Pipeline output includes model-generated text; do not present it as verified research.
