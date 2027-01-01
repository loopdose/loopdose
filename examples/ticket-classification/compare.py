"""Score saved ticket assignments locally with the Loopdose Python SDK."""
import argparse
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    # Use the SDK from the same checkout as this example, including in an isolated Python.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python" / "src"))

from loopdose import build_receipt, verify_run


def compare(sample):
    contract = sample["contract"]
    results = {}
    for name, run in sample["runs"].items():
        items = [
            {"id": row["id"], "reference": {"queue": row["reference"]},
             "output": {"queue": row.get(name)}}
            for row in sample["tickets"]
        ]
        verified = verify_run(contract, items)
        receipt = build_receipt(
            contract, verified, {"id": name, "version": "fixture-1"},
            mode="synthetic_benchmark", currency="USD",
            costs=run["batch_costs_usd_micros"], retries=run["retries"],
        )
        results[name] = {key: receipt[key] for key in (
            "accepted", "attempted", "retries", "acceptance_rate", "meets_minimum",
            "full_cost_micros", "cost_per_accepted_micros",
        )}
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", nargs="?", type=Path,
                        default=Path(__file__).with_name("sample.json"))
    args = parser.parse_args()
    print(json.dumps(compare(json.loads(args.sample.read_text(encoding="utf-8"))), indent=2))
