"""Runs every fixture through all three layers and prints a summary table.

    python3 src/run_all.py                 # mock mode
    LLM_MODE=real python3 src/run_all.py   # real mode (needs ANTHROPIC_API_KEY)
"""

import glob
from pathlib import Path

import validate

FIX = Path(__file__).parent.parent / "fixtures"


def count_layer(spec_path, layer):
    spec = validate.load_json(spec_path)
    schema = validate.load_json(validate.SCHEMA_PATH)
    if layer == 1:
        return len(validate.layer1_schema(spec, schema))
    if layer == 2:
        return len(validate.layer2_rules(spec))
    if layer == 3:
        return len(validate.layer3_llm(spec))


def main():
    files = sorted(glob.glob(str(FIX / "*.json")))
    print(f"{'fixture':<40} {'L1':>3} {'L2':>3} {'L3':>3}")
    print("-" * 52)
    for f in files:
        name = Path(f).name
        l1 = count_layer(f, 1)
        l2 = count_layer(f, 2) if l1 == 0 else "-"
        l3 = count_layer(f, 3) if l1 == 0 else "-"
        print(f"{name:<40} {l1:>3} {str(l2):>3} {str(l3):>3}")


if __name__ == "__main__":
    main()
