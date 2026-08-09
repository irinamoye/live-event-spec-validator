# Results

The point of this doc isn't to show the tool passing — it's where the LLM layer
can and can't be trusted. Deterministic layers are reproducible (`python3 src/run_all.py`);
LLM results were run in real mode against Claude Sonnet.

## Module A — what each layer caught

| Fixture | Caught by | LLM correct? |
|---|---|---|
| bad event_id / bad type / missing field | L1 schema | — |
| end-before-start / bonus-outside-window / featured-not-in-pool | L2 rules | — |
| local-time window crosses DST | L3 LLM | yes |
| half-hour-offset region | L3 LLM | yes |
| shiny flagged for species with none | L3 LLM | **~6/10 runs** |
| two clean specs | (should pass) | **flagged 3 false positives each** |

## The finding that matters

The LLM layer catches real bugs the rules can't (DST, timezone offsets) — but it's
**non-deterministic and imprecise**. On the shiny check specifically, identical input
gave different answers run to run: **caught the bug in ~6 of 10 runs**, and it
over-flagged both valid specs with hallucinated issues (invented a DST problem on a
clean window, invented a "missing stardust" convention, second-guessed a version number).

A check whose recall on a known bug is a coin flip can't gate a release. So the LLM
layer runs **advisory only** — it surfaces candidates for a human, never approves or blocks.

## The fix

Moved the shiny check out of the model into a deterministic Layer 2 lookup
(`data/shiny_registry.json`), for reliability **and cost** — no sense paying per API
call across a full event calendar for a check a static table does for free:

- **10 of 10 runs caught** the bug — `python3 src/validate.py fixtures/broken_shiny_that_doesnt_exist.json --layer 2`
- **Zero false positives**, no API key, instant.

The model was worse at its own specialty than a six-line table, and charged per call
to be worse. The LLM keeps only checks that genuinely need open-ended reasoning.

## Modules B & C (brief)

**B — Consistency:** flags an event whose config is valid but breaks the pattern of its
peers (2x candy where every other Community Day gives 3x). `python3 src/consistency.py fixtures/`

**C — Outcome analysis:** computes event metrics in Python, then has the LLM write the
postmortem narrative around them — the model never computes a number itself.
