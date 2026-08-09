# Live Event Spec Validator

**Event schema reconstructed from publicly documented live-event behavior. No proprietary formats, internal systems, or tooling referenced.**

A three-part toolkit for validating live-event configurations before activation, catching drift across a set of events, and generating post-event reports. Built to explore where AI-assisted validation can be trusted in a live-ops workflow — and where a human still needs to hold the gate.

I validated live-event content by hand for years on a location-based mobile game. This is a small version of the tooling I wished existed: it pushes every check it can down to deterministic code, and only escalates to an LLM the problems that genuinely need world knowledge or judgment.

## The three modules

| Module | JD clause it maps to | What it does |
|---|---|---|
| **A — Validate** (`validate.py`) | validate event specs | Three layers: schema → deterministic rules → LLM semantic pass. Each layer only handles what the layer below it can't. |
| **B — Consistency** (`consistency.py`) | improve consistency across live event setups | Flags an event whose config is individually legal but breaks the pattern of its peers (e.g. 2x candy where every other Community Day gives 3x). |
| **C — Analyze** (`analyze.py`) | automated analysis of performance and operational outcomes | Compares spec against post-event metrics and drafts a postmortem. Numbers computed in Python; the LLM only writes prose around facts it's handed. |

## Design principle: cheapest layer first, human last

The ordering is the whole idea. Schema and rule checks are free, instant, and never hallucinate, so they do as much as possible. The LLM is expensive and non-deterministic, so it only sees problems that need world knowledge — a shiny flagged for a species that has none, a local-time window crossing a DST boundary, a half-hour-offset region. And some judgments (is this event generous enough for players? does it meet brand approval?) are **never automated** — those are called out explicitly in each module.

## Run it

```bash
pip install jsonschema
# optional, for the real LLM layer:  pip install anthropic

# Module A — validate one spec
python src/validate.py fixtures/broken_shiny_that_doesnt_exist.json

# Module B — consistency across the whole fixture set
python src/consistency.py fixtures/

# Module C — post-event report
python src/analyze.py fixtures/clean_community_day.json fixtures/metrics/community_day_metrics.json
```

Runs in **mock mode** by default (deterministic, no API key needed). To use a real model:

```bash
export LLM_MODE=real
export ANTHROPIC_API_KEY=sk-...
python src/validate.py fixtures/broken_dst_crossing.json --layer 3
```

## What the LLM caught, missed, and what I'd still gate manually

See `RESULTS.md` for the run across all fixtures, including the LLM's false positives and misses — the part that matters most.
