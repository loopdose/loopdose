"""Local Task Contract checks and the field_match verifier.

Same rules as the Loopdose server and the npm package (checked against the
shared vectors in packages/verify-vectors.json). Runs on your machine: no
documents, outputs or references leave it.
"""
import math
import re
import unicodedata
from datetime import date

CONTRACT_VERSION = "loopdose.task-contract/0.1"
MAX_TASK_LENGTH = 2000
FIELD_TYPES = ("text", "id", "number", "date")
EVIDENCE_LEVELS = ("documented", "provider_submitted", "measured_execution", "reported_production",
                   "accepted_outcome", "external_transaction")
# Same list as the server's contract.mjs: USD, EUR and every currency with an ECB daily reference rate.
CURRENCIES = ("USD", "EUR", "JPY", "CZK", "DKK", "GBP", "HUF", "PLN", "RON", "SEK", "CHF", "ISK", "NOK", "TRY",
              "AUD", "BRL", "CAD", "CNY", "HKD", "IDR", "ILS", "INR", "KRW", "MXN", "MYR", "NZD", "PHP", "SGD", "THB", "ZAR")
_TOP = ("version", "task", "unit", "acceptance", "volume", "budget", "rights", "recovery_owner", "evidence_required")
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_NAME = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
_MONTHS = {
    "jan": 1, "january": 1, "ene": 1, "enero": 1, "feb": 2, "february": 2, "febrero": 2, "mar": 3, "march": 3, "marzo": 3,
    "apr": 4, "april": 4, "abr": 4, "abril": 4, "may": 5, "mayo": 5, "jun": 6, "june": 6, "junio": 6, "jul": 7, "july": 7, "julio": 7,
    "aug": 8, "august": 8, "ago": 8, "agosto": 8, "sep": 9, "sept": 9, "september": 9, "septiembre": 9, "oct": 10, "october": 10, "octubre": 10,
    "nov": 11, "november": 11, "noviembre": 11, "dec": 12, "december": 12, "dic": 12, "diciembre": 12,
}


class ContractError(ValueError):
    """The Task Contract or the items are invalid."""


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _js_str(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def _strip_marks(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not ("\u0300" <= c <= "\u036f"))


def _task_text(value, label="task"):
    if not isinstance(value, str) or _CTRL.search(value):
        raise ContractError("Invalid " + label)
    if len(value) > MAX_TASK_LENGTH:
        raise ContractError(f"{label} must contain at most {MAX_TASK_LENGTH} Unicode characters; received {len(value)}")
    return value


def _text(x, lo, hi, label):
    if not isinstance(x, str) or _CTRL.search(x):
        raise ContractError("Invalid " + label)
    t = x.strip()
    if not lo <= len(t) <= hi:
        raise ContractError("Invalid " + label)
    return t


def _only(obj, keys, label):
    for k in obj:
        if k not in keys:
            raise ContractError("Unknown field in " + label + ": " + k)


def validate_contract(c):
    """Return a normalised copy of a Task Contract or raise ContractError."""
    if not isinstance(c, dict):
        raise ContractError("Task contract must be an object")
    _only(c, _TOP, "contract")
    if "version" in c and c["version"] != CONTRACT_VERSION:
        raise ContractError("Unsupported contract version")
    out = {"version": CONTRACT_VERSION, "task": _text(_task_text(c.get("task")), 5, MAX_TASK_LENGTH, "task"), "unit": _text(c.get("unit"), 1, 60, "unit")}
    a = c.get("acceptance")
    if not isinstance(a, dict):
        raise ContractError("acceptance is required")
    _only(a, ("verifier", "fields", "min_fields", "min_acceptance_rate"), "acceptance")
    if a.get("verifier") != "field_match":
        raise ContractError("Only the field_match verifier is available")
    fields_in = a.get("fields")
    if not isinstance(fields_in, list) or not 1 <= len(fields_in) <= 30:
        raise ContractError("acceptance.fields needs 1 to 30 fields")
    names, fields = set(), []
    for f in fields_in:
        if not isinstance(f, dict):
            raise ContractError("Invalid acceptance field")
        _only(f, ("name", "type", "tolerance", "allow_unknown"), "acceptance field")
        name = f.get("name")
        if not isinstance(name, str) or not _NAME.match(name):
            raise ContractError("Invalid field name")
        if name in names:
            raise ContractError("Duplicate field name: " + name)
        names.add(name)
        if f.get("type") not in FIELD_TYPES:
            raise ContractError("Invalid field type for " + name)
        field = {"name": name, "type": f["type"]}
        if "tolerance" in f:
            t = f["tolerance"]
            if f["type"] != "number" or not _is_num(t) or not 0 <= t <= 1000:
                raise ContractError("Invalid tolerance for " + name)
            field["tolerance"] = t
        if "allow_unknown" in f:
            if not isinstance(f["allow_unknown"], bool):
                raise ContractError("Invalid allow_unknown for " + name)
            if f["allow_unknown"]:
                field["allow_unknown"] = True
        fields.append(field)
    min_fields = a.get("min_fields", len(fields))
    if not isinstance(min_fields, int) or isinstance(min_fields, bool) or not 1 <= min_fields <= len(fields):
        raise ContractError("Invalid acceptance.min_fields")
    out["acceptance"] = {"verifier": "field_match", "fields": fields, "min_fields": min_fields}
    if "min_acceptance_rate" in a:
        m = a["min_acceptance_rate"]
        if not _is_num(m) or not 0 < m <= 1:
            raise ContractError("Invalid acceptance.min_acceptance_rate")
        out["acceptance"]["min_acceptance_rate"] = m
    if "volume" in c:
        v = c["volume"]
        if not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= 100000000:
            raise ContractError("Invalid volume")
        out["volume"] = v
    if "budget" in c:
        b = c["budget"]
        if not isinstance(b, dict):
            raise ContractError("Invalid budget")
        _only(b, ("max_per_accepted", "currency"), "budget")
        m = b.get("max_per_accepted")
        if not _is_num(m) or not 0 <= m <= 1000000:
            raise ContractError("Invalid budget.max_per_accepted")
        if b.get("currency") not in CURRENCIES:
            raise ContractError("Invalid budget.currency")
        out["budget"] = {"max_per_accepted": m, "currency": b["currency"]}
    if "rights" in c:
        r = c["rights"]
        if not isinstance(r, dict):
            raise ContractError("Invalid rights")
        _only(r, ("data_retention", "training_use"), "rights")
        if "data_retention" in r and r["data_retention"] not in ("none", "transient", "provider_policy"):
            raise ContractError("Invalid rights.data_retention")
        if "training_use" in r and r["training_use"] not in ("forbidden", "allowed"):
            raise ContractError("Invalid rights.training_use")
        out["rights"] = dict(r)
    if "recovery_owner" in c:
        if c["recovery_owner"] not in ("provider", "operator", "agent", "shared"):
            raise ContractError("Invalid recovery_owner")
        out["recovery_owner"] = c["recovery_owner"]
    if "evidence_required" in c:
        if c["evidence_required"] not in EVIDENCE_LEVELS:
            raise ContractError("Invalid evidence_required")
        out["evidence_required"] = c["evidence_required"]
    return out


def norm_text(v):
    if v is None:
        return None
    s = re.sub(r"[^a-z0-9]+", " ", _strip_marks(_js_str(v)).lower()).strip()
    return s or None


def norm_id(v):
    if v is None:
        return None
    s = re.sub(r"[^A-Z0-9]", "", unicodedata.normalize("NFKD", _js_str(v)).upper())
    return s or None


def norm_number(v):
    if _is_num(v):
        return float(v) if math.isfinite(v) else None
    if not isinstance(v, str):
        return None
    s = re.sub(r"[^0-9.,\-]", "", v)
    if not re.search(r"[0-9]", s):
        return None
    neg = s.startswith("-")
    s = s.replace("-", "")
    lc, ld = s.rfind(","), s.rfind(".")
    if lc >= 0 and ld >= 0:
        dec = "," if lc > ld else "."
        thou = "." if dec == "," else ","
        s = s.replace(thou, "").replace(dec, ".", 1)
    elif lc >= 0 or ld >= 0:
        parts = s.split("," if lc >= 0 else ".")
        tail = parts[-1]
        thousands = len(tail) == 3 and len(parts) >= 2 and not re.fullmatch(r"0*", parts[0])
        s = "".join(parts) if thousands else "".join(parts[:-1]) + "." + tail
    try:
        n = float(s)
    except ValueError:
        return None
    if not math.isfinite(n):
        return None
    return -n if neg else n


def _iso(y, m, d):
    if y < 100:
        y += 2000
    try:
        return date(y, m, d).isoformat()
    except ValueError:
        return None


def norm_date(v):
    """Numeric dates are read day-first (31/12/2026) unless they start with a 4-digit year."""
    if v is None:
        return None
    s = _strip_marks(_js_str(v).strip().lower())
    m = re.match(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if m:
        return _iso(int(m[1]), int(m[2]), int(m[3]))
    m = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})$", s)
    if m:
        return _iso(int(m[3]), int(m[2]), int(m[1]))
    m = re.match(r"^(\d{1,2})(?:st|nd|rd|th)?[\s-]+(?:de\s+)?([a-z]+)\.?,?[\s-]+(?:de\s+)?(\d{4})$", s)
    if m and m[2] in _MONTHS:
        return _iso(int(m[3]), _MONTHS[m[2]], int(m[1]))
    m = re.match(r"^([a-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})$", s)
    if m and m[1] in _MONTHS:
        return _iso(int(m[3]), _MONTHS[m[1]], int(m[2]))
    return None


_MISSING = object()  # a reference key that is absent, as opposed to an explicit null


def _empty(v):
    return v is None or v is _MISSING or (isinstance(v, str) and v.strip() == "")


def field_matches(field, output, reference):
    # allow_unknown: a null reference means the value cannot be known from the input,
    # so only an empty output is right. Without it a null reference never matches.
    if reference is _MISSING:
        return False
    if reference is None:
        return bool(field.get("allow_unknown")) and _empty(output)
    if output is _MISSING:
        output = None
    if field["type"] == "number":
        a, b = norm_number(output), norm_number(reference)
        return a is not None and b is not None and abs(a - b) <= field.get("tolerance", 0.01) + 1e-9
    norm = {"date": norm_date, "id": norm_id}.get(field["type"], norm_text)
    a, b = norm(output), norm(reference)
    return a is not None and b is not None and a == b


def verify_run(contract, items):
    """Check outputs against references. Returns match booleans only, never values."""
    c = validate_contract(contract)
    if not isinstance(items, list) or not 1 <= len(items) <= 10000:
        raise ContractError("items must be an array of 1 to 10000 units")
    fields, min_fields = c["acceptance"]["fields"], c["acceptance"]["min_fields"]
    results = []
    for i, item in enumerate(items):
        if not isinstance(item, dict) or not isinstance(item.get("output"), dict) or not isinstance(item.get("reference"), dict):
            raise ContractError("Each item needs output and reference objects")
        matches, matched = {}, 0
        for f in fields:
            ok = field_matches(f, item["output"].get(f["name"], _MISSING), item["reference"].get(f["name"], _MISSING))
            matches[f["name"]] = ok
            matched += ok
        uid = str(i + 1) if "id" not in item else ("null" if item["id"] is None else _js_str(item["id"])[:80])
        results.append({"id": uid, "accepted": matched >= min_fields, "matched": matched, "fields": matches})
    accepted = sum(r["accepted"] for r in results)
    out = {
        "contract_version": c["version"], "verifier": "field_match",
        "attempted": len(results), "accepted": accepted,
        "acceptance_rate": math.floor(accepted / len(results) * 10000 + 0.5) / 10000,
    }
    if "min_acceptance_rate" in c["acceptance"]:
        out["meets_minimum"] = accepted / len(results) >= c["acceptance"]["min_acceptance_rate"]
    out["items"] = results
    return out


def cost_per_accepted(total_cost, accepted):
    """Every attributable cost divided by accepted units. None when nothing was accepted."""
    if not _is_num(total_cost) or total_cost < 0 or not isinstance(accepted, int) or isinstance(accepted, bool) or accepted < 0:
        raise ContractError("Invalid cost or accepted count")
    return None if accepted == 0 else total_cost / accepted
