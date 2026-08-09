"""Module A — Spec Validator.

Validates one event spec through three layers, cheapest first. Each layer only
handles what the layer below it cannot: schema catches shape errors, rules catch
cross-field logic, the LLM catches semantic problems that need world knowledge.
Deterministic checks are pushed as low as possible so the LLM is only used where
it has to be.

    python src/validate.py fixtures/broken_end_before_start.json
    python src/validate.py fixtures/clean_community_day.json --layer 3
"""

import argparse
import json
from datetime import datetime
from pathlib import Path

from jsonschema import Draft7Validator
from llm import ask_json

SCHEMA_PATH = Path(__file__).parent.parent / "schema" / "event_schema.json"
SHINY_REGISTRY_PATH = Path(__file__).parent.parent / "data" / "shiny_registry.json"


def load_json(path):
    with open(path) as f:
        return json.load(f)


def parse_dt(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def layer1_schema(spec, schema):
    validator = Draft7Validator(schema)
    issues = []
    for err in validator.iter_errors(spec):
        loc = ".".join(str(p) for p in err.path) or "(root)"
        issues.append(f"{loc}: {err.message}")
    return issues


def layer2_rules(spec):
    issues = []

    try:
        start = parse_dt(spec["start_time"])
        end = parse_dt(spec["end_time"])
        if end <= start:
            issues.append(f"end_time ({spec['end_time']}) is not after start_time ({spec['start_time']})")
    except (KeyError, ValueError):
        pass

    for i, bonus in enumerate(spec.get("bonuses", [])):
        if "bonus_start" in bonus and "bonus_end" in bonus:
            try:
                bs, be = parse_dt(bonus["bonus_start"]), parse_dt(bonus["bonus_end"])
                if bs < start or be > end:
                    issues.append(f"bonus[{i}] ({bonus['type']}) window extends outside the event window")
                if be <= bs:
                    issues.append(f"bonus[{i}] ({bonus['type']}) bonus_end is not after bonus_start")
            except (ValueError, NameError):
                pass

    pool = set(spec.get("spawn_pool", []))
    if pool:
        for feat in spec.get("featured_species", []):
            if feat["species_id"] not in pool:
                issues.append(f"featured species '{feat['species_id']}' is not present in spawn_pool")

    # Shiny availability: a deterministic lookup replaces the LLM's unreliable check.
    # Only species with a known status are checked, so this never false-positives.
    try:
        known = load_json(SHINY_REGISTRY_PATH).get("shiny_available", {})
        for i, feat in enumerate(spec.get("featured_species", [])):
            sid = feat.get("species_id")
            if feat.get("shiny_available") and known.get(sid) is False:
                issues.append(
                    f"featured_species[{i}] '{sid}': shiny_available is true, "
                    f"but no shiny form is released for this species (per shiny registry)"
                )
    except (FileNotFoundError, ValueError):
        pass

    return issues


def layer3_llm(spec):
    system = (
        "You are a live-event QA reviewer for a location-based mobile game. "
        "You are given ONE event spec as JSON. Identify SEMANTIC problems that a "
        "schema and simple rules cannot catch, such as: a shiny flagged available "
        "for a species that has no shiny form; a local-time event window that "
        "crosses a daylight-saving transition (some regions get 23 or 25 hours); "
        "regions with half-hour or 45-minute UTC offsets being handled as whole "
        "hours; bonuses that contradict each other; a min_client_version that seems "
        "implausible for the featured content. "
        "Return ONLY a JSON array. Each element: "
        '{"severity": "high|medium|low", "field": "<path>", "issue": "<short>", "reasoning": "<why>"}. '
        "If you find nothing, return []."
    )
    user = "Event spec:\n" + json.dumps(spec, indent=2)
    return ask_json(system, user, mock_answer=_mock_for(spec))


def _mock_for(spec):
    """Canned LLM answers keyed to demo fixtures, so mock mode is realistic."""
    canned = {
        "evt_shiny_that_doesnt_exist": [{
            "severity": "high", "field": "featured_species[0].shiny_available",
            "issue": "shiny flagged for a species with no released shiny form",
            "reasoning": "shiny_available is true but this species has no shiny variant in the game."
        }],
        "evt_dst_crossing": [{
            "severity": "high", "field": "start_time/end_time",
            "issue": "local-time window crosses a DST transition",
            "reasoning": "activation_mode is local_time and the window spans a clock change, so some regions get 23 or 25 hours of event, not the intended duration."
        }],
        "evt_half_hour_offset": [{
            "severity": "medium", "field": "regions",
            "issue": "half-hour-offset region under a local_time event",
            "reasoning": "India (UTC+5:30) and similar offsets can drift if activation is computed on whole-hour boundaries."
        }],
    }
    return canned.get(spec.get("event_id", ""), [])


def validate(spec_path, only_layer=None):
    spec = load_json(spec_path)
    schema = load_json(SCHEMA_PATH)

    print(f"\n=== Validating {Path(spec_path).name} ===")
    total = 0

    if only_layer in (None, 1):
        issues = layer1_schema(spec, schema)
        total += len(issues)
        _report("LAYER 1  schema", issues)
        if issues and only_layer is None:
            print("\n(stopping: fix schema errors before deeper checks)")
            return total

    if only_layer in (None, 2):
        issues = layer2_rules(spec)
        total += len(issues)
        _report("LAYER 2  rules", issues)

    if only_layer in (None, 3):
        issues = layer3_llm(spec)
        total += len(issues)
        _report_llm("LAYER 3  llm", issues)

    print(f"\nTOTAL findings: {total}\n")
    return total


def _report(label, issues):
    print(f"\n{label}: {len(issues)} finding(s)")
    for x in issues:
        print(f"  - {x}")


def _report_llm(label, issues):
    print(f"\n{label}: {len(issues)} finding(s)")
    for x in issues:
        print(f"  [{x.get('severity','?').upper()}] {x.get('field','?')}: {x.get('issue','?')}")
        print(f"      -> {x.get('reasoning','')}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--layer", type=int, choices=[1, 2, 3], default=None, help="run only one layer")
    args = ap.parse_args()
    validate(args.spec, only_layer=args.layer)
