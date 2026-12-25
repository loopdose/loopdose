"""Measure providers on your own sample, on your machine, with your own keys.

Give a Task Contract, 1 to 50 of your documents with their correct values, and
2 to 4 runners (built-in provider adapters or your own functions). Every
document goes through every runner; outputs are checked with the same
field_match rule; you get accept rate, full cost per accepted result and
latency for each. Nothing is sent to Loopdose: documents, values and keys stay
here. Build a receipt from the result only if you choose to share counts.
"""
import time

from .receipt import build_receipt
from .verify import ContractError, validate_contract, verify_run

MAX_DOCUMENTS = 50


class Runner:
    """One way to do the task. `run(document) -> dict of contract field values`.

    cost_per_call: what one call costs you (provider fee), in `currency`. Give
    the price you actually pay; Loopdose never fills it in for you.
    """

    def __init__(self, name, run, cost_per_call=None, currency="USD", capability_id=None, version="custom"):
        if not callable(run):
            raise ContractError("run must be callable")
        if cost_per_call is not None and (not isinstance(cost_per_call, (int, float)) or cost_per_call < 0):
            raise ContractError("Invalid cost_per_call")
        if currency not in ("EUR", "USD"):
            raise ContractError("Invalid currency")
        self.name, self.run, self.cost_per_call, self.currency = str(name)[:80], run, cost_per_call, currency
        self.capability_id, self.version = capability_id, str(version)[:80]


def measure_sample(contract, samples, runners, extra_costs=None):
    """samples: [{"id": "...", "document": <bytes or path or anything your runners take>, "reference": {...}}]

    extra_costs: optional {"review": x, "compute": y, ...} per document, added
    to every runner so the cost is complete, not just the provider fee.
    Returns {"results": [...], "best": ..., "note": ...}; never raises on a
    provider error: a failed call counts as a rejected unit and is reported.
    """
    c = validate_contract(contract)
    if not isinstance(samples, list) or not 1 <= len(samples) <= MAX_DOCUMENTS:
        raise ContractError("samples must hold 1 to %d documents" % MAX_DOCUMENTS)
    for s in samples:
        if not isinstance(s, dict) or "document" not in s or not isinstance(s.get("reference"), dict):
            raise ContractError("Each sample needs document and reference")
    if not isinstance(runners, list) or not 1 <= len(runners) <= 4 or not all(isinstance(r, Runner) for r in runners):
        raise ContractError("Give 1 to 4 Runner objects")
    extra = extra_costs or {}
    for k, v in extra.items():
        if k not in ("compute", "review", "correction", "other", "setup") or not isinstance(v, (int, float)) or v < 0:
            raise ContractError("Invalid extra cost: " + str(k))

    results = []
    for r in runners:
        items, errors, latencies = [], [], []
        for i, s in enumerate(samples):
            t0 = time.monotonic()
            try:
                out = r.run(s["document"])
                if not isinstance(out, dict):
                    raise ValueError("runner returned %s, not a dict" % type(out).__name__)
            except Exception as e:  # a failed call is a rejected unit, not a crash
                out = {}
                errors.append({"id": str(s.get("id", i + 1)), "error": str(e)[:200]})
            latencies.append(int((time.monotonic() - t0) * 1000))
            items.append({"id": str(s.get("id", i + 1)), "output": out, "reference": s["reference"]})
        v = verify_run(c, items)
        n = len(samples)
        provider = None if r.cost_per_call is None else r.cost_per_call * n
        total = None if provider is None else provider + sum(extra.values()) * n
        per_accepted = None if total is None or v["accepted"] == 0 else total / v["accepted"]
        res = {
            "runner": r.name, "capability_id": r.capability_id, "version": r.version,
            "attempted": v["attempted"], "accepted": v["accepted"], "acceptance_rate": v["acceptance_rate"],
            "meets_minimum": v.get("meets_minimum"), "errors": errors,
            "cost": {"currency": r.currency, "provider": provider, "total": total, "per_accepted": per_accepted,
                     "basis": "provider fee you entered" + (" + " + ", ".join(sorted(extra)) if extra else "")},
            "latency_ms": {"median": sorted(latencies)[len(latencies) // 2], "max": max(latencies)},
            "fields": {f["name"]: sum(it["fields"][f["name"]] for it in v["items"]) / n for f in c["acceptance"]["fields"]},
        }
        if r.capability_id:
            costs = {"provider": None if provider is None else round(provider * 1e6)}
            for k, val in extra.items():
                costs[k] = round(val * n * 1e6)
            try:
                res["receipt"] = build_receipt(c, v, {"id": r.capability_id, "version": r.version},
                                               mode="production_reported", currency=r.currency, costs=costs,
                                               latency_ms=res["latency_ms"]["median"])
            except ContractError:
                pass
        results.append(res)

    minimum = c["acceptance"].get("min_acceptance_rate")
    ok = [x for x in results if minimum is None or x["acceptance_rate"] >= minimum]
    priced = [x for x in ok if x["cost"]["per_accepted"] is not None]
    best = min(priced, key=lambda x: x["cost"]["per_accepted"])["runner"] if priced else (
        max(ok, key=lambda x: x["acceptance_rate"])["runner"] if ok else None)
    return {
        "kind": "loopdose.sample-measurement/0.1", "documents": len(samples), "results": results, "best": best,
        "best_basis": "lowest cost per accepted result among runners meeting your minimum" if priced else
                      "highest accept rate meeting your minimum (no complete costs)" if ok else "no runner met your minimum",
        "note": "Measured on your sample only, on your machine. Nothing was sent to Loopdose. To get your position "
                "next to published measurements, send a result's receipt with submit_outcome_receipt (counts and costs only).",
    }
