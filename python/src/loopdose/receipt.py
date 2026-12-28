"""Outcome Receipt: a minimized, self-reported record of one run under a Task
Contract. Counts and costs only: never documents, outputs, references or unit
IDs. Not signed, not independently checked, not a payment. Same rules as the
Loopdose server (receipt.mjs): money in integer micros, None means unknown, and
the cost per accepted outcome only when every cost is known."""
import hashlib
import json
import re
import uuid
from datetime import datetime, timezone

from .verify import ContractError, validate_contract

RECEIPT_VERSION = "loopdose.receipt/0.1"
COST_KEYS = ("provider", "compute", "review", "correction", "other", "setup")
# Why a receipt replaces an earlier one of the same sender (same as receipt.mjs).
CORRECTION_REASONS = ("late_error", "cost_correction", "count_correction", "other")
_SLUG = re.compile(r"^[a-z0-9][a-z0-9._-]{0,79}$")
# An operator's own route, not in the catalog, is named "own.<name>" (same as receipt.mjs, L199):
# kept apart, unreviewed, never in a public answer. Its stages go only with route_consent.
OWN_ROUTE_PREFIX = "own."
ROUTE_ROLES = ("ocr", "extraction", "model", "review", "tool", "other")
ROUTE_SOURCES = ("observed", "declared")
_ROUTE_NAME = re.compile(r"^[a-z0-9][a-z0-9._-]{0,59}$")
_STAGE_KEYS = ("role", "capability_id", "provider", "version", "source")


# Sample conditions and cost basis (same as receipt.mjs, L201).
DOCUMENT_QUALITY = ("clean", "mixed", "degraded", "unknown")
COST_BASIS = ("invoice", "list_price", "estimate", "unknown")
_LANG = re.compile(r"^[a-z]{2,3}$")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_COND_KEYS = ("document_quality", "languages", "period_start", "period_end", "cost_basis")


def validate_conditions(c):
    """{"document_quality", "languages", "period_start", "period_end", "cost_basis"}, all optional, at least one.
    cost_basis: invoice (amount billed), list_price (published prices x usage) or estimate."""
    import datetime
    if not isinstance(c, dict) or not c or set(c) - set(_COND_KEYS):
        raise ContractError("Invalid conditions")
    if "document_quality" in c and c["document_quality"] not in DOCUMENT_QUALITY:
        raise ContractError("Invalid conditions.document_quality")
    if "cost_basis" in c and c["cost_basis"] not in COST_BASIS:
        raise ContractError("Invalid conditions.cost_basis")
    if "languages" in c:
        langs = c["languages"]
        if not isinstance(langs, list) or not 1 <= len(langs) <= 10 or len(set(langs)) != len(langs) \
                or any(not isinstance(l, str) or not _LANG.match(l) for l in langs):
            raise ContractError("Invalid conditions.languages")
    for k in ("period_start", "period_end"):
        if k in c:
            if not isinstance(c[k], str) or not _DAY.match(c[k]):
                raise ContractError("Invalid conditions." + k)
            try:
                datetime.date.fromisoformat(c[k])
            except ValueError:
                raise ContractError("Invalid conditions." + k)
    if "period_start" in c and "period_end" in c and c["period_start"] > c["period_end"]:
        raise ContractError("conditions.period_start is after period_end")
    return {k: (sorted(c[k]) if k == "languages" else c[k]) for k in _COND_KEYS if k in c}


def is_own_route(capability_id):
    return isinstance(capability_id, str) and capability_id.startswith(OWN_ROUTE_PREFIX) \
        and len(capability_id) > len(OWN_ROUTE_PREFIX) and bool(_SLUG.match(capability_id))


def validate_route(route):
    """route: {"stages": [{"role", "source", optional "capability_id", "provider", "version"}]}, 1 to 8 stages.
    source is "observed" (seen in the run) or "declared" (stated by the operator)."""
    if not isinstance(route, dict) or set(route) != {"stages"}:
        raise ContractError("Invalid route")
    stages = route["stages"]
    if not isinstance(stages, list) or not 1 <= len(stages) <= 8:
        raise ContractError("route.stages needs 1 to 8 stages")
    out = []
    for st in stages:
        if not isinstance(st, dict) or set(st) - set(_STAGE_KEYS):
            raise ContractError("Invalid route stage")
        if st.get("role") not in ROUTE_ROLES or st.get("source") not in ROUTE_SOURCES:
            raise ContractError("Invalid route stage role or source")
        if "capability_id" in st and not _SLUG.match(str(st["capability_id"])):
            raise ContractError("Invalid route stage capability_id")
        if "provider" in st and not _ROUTE_NAME.match(str(st["provider"])):
            raise ContractError("Invalid route stage provider")
        if "version" in st and (not isinstance(st["version"], str) or not 0 < len(st["version"]) <= 80):
            raise ContractError("Invalid route stage version")
        out.append({k: st[k] for k in _STAGE_KEYS if k in st})
    return {"stages": out}


def _micros(v):
    return v is None or (isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 2**53 - 1)


def _canonical(v):
    if isinstance(v, list):
        return "[" + ",".join(_canonical(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + _canonical(v[k]) for k in sorted(v)) + "}"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return json.dumps(v, ensure_ascii=False)


def contract_fingerprint(contract):
    """sha256 of the validated contract with sorted keys and no spaces."""
    return "sha256:" + hashlib.sha256(_canonical(validate_contract(contract)).encode("utf-8")).hexdigest()


EVALUATION_VERSION = "loopdose.evaluation/0.1"


def evaluation_definition(contract):
    """The evaluation rule alone: unit, verifier, fields and min_fields. Task wording,
    budget, volume, rights and the minimum acceptance rate are the agent's decision
    and do not split runs under the same rule (same as receipt.mjs, D20)."""
    c = validate_contract(contract)
    a = c["acceptance"]
    return {"version": EVALUATION_VERSION, "unit": c["unit"],
            "acceptance": {"verifier": a["verifier"], "fields": a["fields"], "min_fields": a["min_fields"]}}


def evaluation_fingerprint(contract):
    """sha256 of the evaluation definition with sorted keys and no spaces."""
    return "sha256:" + hashlib.sha256(_canonical(evaluation_definition(contract)).encode("utf-8")).hexdigest()


def build_receipt(contract, verification, capability, mode="synthetic_benchmark", currency="USD",
                  costs=None, retries=0, latency_ms=None, date=None, corrects=None, route=None, conditions=None):
    """verification: the result of verify_run on the final attempt of every unit."""
    c = validate_contract(contract)
    v = verification or {}
    att, acc = v.get("attempted"), v.get("accepted")
    if not isinstance(att, int) or att < 1 or not isinstance(acc, int) or not 0 <= acc <= att:
        raise ContractError("verification must come from verify_run")
    if not isinstance(capability, dict) or not _SLUG.match(str(capability.get("id", ""))) \
            or not isinstance(capability.get("version"), str) or not 0 < len(capability["version"]) <= 80:
        raise ContractError("Invalid capability id or version")
    if mode not in ("synthetic_benchmark", "production_reported"):
        raise ContractError("Invalid evidence_mode")
    if currency not in ("EUR", "USD"):
        raise ContractError("Invalid currency")
    if not isinstance(retries, int) or isinstance(retries, bool) or retries < 0:
        raise ContractError("Invalid retries")
    if not _micros(latency_ms):
        raise ContractError("Invalid latency_ms")
    costs = costs or {}
    for k in costs:
        if k not in COST_KEYS:
            raise ContractError("Unknown cost: " + k)
    comp = {k: costs.get(k) for k in COST_KEYS}
    for k, val in comp.items():
        if not _micros(val):
            raise ContractError("Invalid cost: " + k)
    full = sum(comp.values()) if all(x is not None for x in comp.values()) else None
    minimum = c["acceptance"].get("min_acceptance_rate")
    if corrects is not None:
        if not isinstance(corrects, dict) or set(corrects) != {"receipt_id", "reason"} \
                or not re.match(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", str(corrects["receipt_id"]), re.I) \
                or corrects["reason"] not in CORRECTION_REASONS:
            raise ContractError("Invalid corrects")
    receipt = {
        "schema_version": RECEIPT_VERSION, "receipt_id": str(uuid.uuid4()),
        "contract_fingerprint": contract_fingerprint(c),
        "evaluation_fingerprint": evaluation_fingerprint(c),
        "capability": {"id": capability["id"], "version": capability["version"]}, "unit": c["unit"],
        "verifier": "field_match", "evidence_mode": mode, "provenance": "self_reported",
        "independent_status": "not_established", "payment_status": "not_evaluated",
        "date_utc": (date or datetime.now(timezone.utc)).strftime("%Y-%m-%d"),
        "attempted": att, "retries": retries, "accepted": acc,
        "acceptance_rate": round(acc / att, 4),
        "meets_minimum": None if minimum is None else acc / att >= minimum,
        "currency": currency, "cost_components_micros": comp, "full_cost_micros": full,
        "cost_per_accepted_micros": None if full is None or acc == 0 else full // acc,
        "latency_ms": latency_ms,
    }
    if corrects is not None:
        receipt["corrects"] = {"receipt_id": corrects["receipt_id"], "reason": corrects["reason"]}
    if route is not None:
        receipt["route"] = validate_route(route)
    if conditions is not None:
        receipt["conditions"] = validate_conditions(conditions)
    return receipt
