"""Module B — Consistency Checker.

Flags an event whose config is individually valid but breaks the pattern of its
peers (e.g. a Community Day granting 2x candy where every other one grants 3x).
This is the error class Module A can't see, because each spec is legal on its own.

    python src/consistency.py fixtures/
"""

import argparse
import glob
import json
from pathlib import Path
from collections import defaultdict, Counter

from llm import ask_json


def load_specs(folder):
    specs = []
    for path in sorted(glob.glob(str(Path(folder) / "*.json"))):
        with open(path) as f:
            try:
                spec = json.load(f)
                spec["_file"] = Path(path).name
                specs.append(spec)
            except json.JSONDecodeError:
                pass
    return specs


def bonus_map(spec):
    return {b["type"]: b["multiplier"] for b in spec.get("bonuses", []) if "type" in b}


def deterministic_drift(specs):
    """Within each event_type, flag any bonus multiplier that deviates from the mode."""
    findings = []
    by_type = defaultdict(list)
    for s in specs:
        by_type[s.get("event_type", "unknown")].append(s)

    for etype, group in by_type.items():
        if len(group) < 2:
            continue

        per_bonus = defaultdict(list)
        for s in group:
            for btype, mult in bonus_map(s).items():
                per_bonus[btype].append((mult, s["_file"]))

        for btype, values in per_bonus.items():
            mults = [m for m, _ in values]
            if len(set(mults)) <= 1:
                continue
            mode_mult = Counter(mults).most_common(1)[0][0]
            for mult, fname in values:
                if mult != mode_mult:
                    findings.append(
                        f"[{etype}] {fname}: {btype} multiplier is {mult}, "
                        f"but {mode_mult} is standard for this event type"
                    )
    return findings


def llm_consistency(specs):
    """LLM pass for non-numeric drift: naming, activation_mode, version conventions."""
    summary = [
        {
            "file": s["_file"],
            "event_type": s.get("event_type"),
            "name": s.get("name"),
            "activation_mode": s.get("activation_mode"),
            "bonuses": bonus_map(s),
            "min_client_version": s.get("min_client_version"),
        }
        for s in specs
    ]
    system = (
        "You are reviewing a SET of live-event specs for internal consistency. "
        "Flag anything inconsistent ACROSS the set that wouldn't show up as a "
        "numeric outlier: naming-convention drift, an event_type using a different "
        "activation_mode than its peers, min_client_version that jumps around, "
        "structural differences. "
        'Return ONLY a JSON array of {"issue": "...", "files": ["..."], "reasoning": "..."}. '
        "If the set looks consistent, return []."
    )
    user = "Event set:\n" + json.dumps(summary, indent=2)
    return ask_json(system, user, mock_answer=[])


def run(folder):
    specs = load_specs(folder)
    print(f"\n=== Consistency check across {len(specs)} specs in {folder} ===")

    drift = deterministic_drift(specs)
    print(f"\nNUMERIC DRIFT: {len(drift)} finding(s)")
    for d in drift:
        print(f"  - {d}")

    llm = llm_consistency(specs)
    print(f"\nLLM CONSISTENCY: {len(llm)} finding(s)")
    for x in llm:
        print(f"  - {x.get('issue','?')} (files: {', '.join(x.get('files', []))})")
        print(f"      -> {x.get('reasoning','')}")
    print()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    args = ap.parse_args()
    run(args.folder)
