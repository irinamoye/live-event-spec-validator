"""Module C — Outcome Analyzer.

Compares an event spec against post-event metrics and drafts a postmortem. All
numbers are computed in Python; the LLM only writes prose around facts it's given
and never computes a statistic itself. That separation keeps the report shippable.

    python src/analyze.py fixtures/clean_community_day.json fixtures/metrics/community_day_metrics.json
"""

import argparse
import json
from llm import ask_json


def load(path):
    with open(path) as f:
        return json.load(f)


def compute_facts(spec, metrics):
    """All arithmetic happens here, not in the model."""
    facts = {}
    facts["event_name"] = spec.get("name")
    facts["event_type"] = spec.get("event_type")

    participants = metrics.get("participants")
    baseline = metrics.get("baseline_participants")
    facts["participants"] = participants
    facts["baseline_participants"] = baseline
    if participants is not None and baseline:
        facts["participation_vs_baseline_pct"] = round((participants - baseline) / baseline * 100, 1)

    started = metrics.get("started_count")
    completed = metrics.get("completed_count")
    if started:
        facts["completion_rate_pct"] = round(completed / started * 100, 1)

    facts["configured_bonuses"] = {b["type"]: b["multiplier"] for b in spec.get("bonuses", [])}
    facts["error_count"] = metrics.get("error_count", 0)
    facts["p1_incidents"] = metrics.get("p1_incidents", 0)

    if participants and metrics.get("error_count"):
        err_rate = metrics["error_count"] / participants
        facts["error_rate_per_participant"] = round(err_rate, 4)
        facts["error_rate_flag"] = err_rate > 0.01

    return facts


def draft_postmortem(facts):
    system = (
        "You are writing a concise post-event report for a live-ops team. "
        "You are given ALREADY-COMPUTED facts about one event. Do NOT invent numbers "
        "or introduce statistics that aren't in the facts. Write: (1) a two-sentence "
        "summary, (2) what went well, (3) what to investigate, (4) one concrete "
        "recommendation for next time. "
        'Return ONLY JSON: {"summary": "...", "went_well": ["..."], '
        '"investigate": ["..."], "recommendation": "..."}.'
    )
    user = "Computed facts:\n" + json.dumps(facts, indent=2)
    return ask_json(system, user, mock_answer=_mock_postmortem(facts))


def _mock_postmortem(f):
    went, investigate = [], []
    if f.get("participation_vs_baseline_pct", 0) > 0:
        went.append(f"Participation was {f['participation_vs_baseline_pct']}% above baseline.")
    if f.get("completion_rate_pct", 0) >= 60:
        went.append(f"Completion rate held at {f['completion_rate_pct']}%.")
    if f.get("error_rate_flag"):
        investigate.append(
            f"Error rate ({f.get('error_rate_per_participant')} per participant) "
            f"exceeded the 1% threshold — {f.get('error_count')} errors total."
        )
    if f.get("p1_incidents", 0) > 0:
        investigate.append(f"{f['p1_incidents']} P1 incident(s) occurred during the window.")
    if not investigate:
        investigate.append("No threshold breaches; nothing flagged for follow-up.")
    return {
        "summary": f"{f.get('event_name')} ({f.get('event_type')}) drew "
                   f"{f.get('participants')} participants against a baseline of "
                   f"{f.get('baseline_participants')}.",
        "went_well": went or ["Event ran without threshold breaches."],
        "investigate": investigate,
        "recommendation": "Compare this event's bonus configuration against the "
                          "next same-type event to confirm the participation lift repeats.",
    }


def run(spec_path, metrics_path):
    spec = load(spec_path)
    metrics = load(metrics_path)
    facts = compute_facts(spec, metrics)
    report = draft_postmortem(facts)

    print(f"\n=== Post-Event Report: {facts.get('event_name')} ===\n")
    print("COMPUTED FACTS (deterministic):")
    for k, v in facts.items():
        print(f"  {k}: {v}")
    print("\nNARRATIVE (LLM, from the facts above):\n")
    print("Summary:", report["summary"])
    print("\nWhat went well:")
    for x in report["went_well"]:
        print(f"  + {x}")
    print("\nInvestigate:")
    for x in report["investigate"]:
        print(f"  ? {x}")
    print("\nRecommendation:", report["recommendation"], "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("metrics")
    args = ap.parse_args()
    run(args.spec, args.metrics)
