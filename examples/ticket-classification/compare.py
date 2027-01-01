"""Score saved ticket assignments locally with the Loopdose Python SDK."""
import argparse
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    # Use the SDK from the same checkout as this example, including in an isolated Python.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python" / "src"))

from loopdose import build_receipt, verify_run


class InvalidTicketID(ValueError):
    """The batch cannot be scored as one row per distinct ticket."""


def compare(sample):
    ticket_ids = set()
    for ticket in sample["tickets"]:
        key = ticket.get("id") if isinstance(ticket, dict) else None
        if not isinstance(key, str) or not key.strip() or key.strip() in ticket_ids:
            raise InvalidTicketID("Supply one distinct nonempty string ID per ticket.")
        ticket_ids.add(key.strip())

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
    try:
        results = compare(json.loads(args.sample.read_text(encoding="utf-8")))
    except InvalidTicketID as error:
        parser.error(str(error))
    print(json.dumps(results, indent=2))
