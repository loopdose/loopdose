#!/usr/bin/env python3
"""Offline first-value recipe: use the published SDK, not a second verifier."""
import argparse
import hashlib
import hmac
import json
import re
import secrets
import os
import sys
import uuid
from pathlib import Path
from urllib.request import Request, urlopen

from loopdose import build_receipt, contract_fingerprint, validate_contract, verify_run

SHARE_KIND = "loopdose.shareable-result/0.1"
# Evidence modes the published SDK accepts. The batch declares its own: a synthetic or
# benchmark sample must never be labelled as production (L185).
EVIDENCE_MODES = ("production_reported", "synthetic_benchmark")
# Network use (MASTERPLAN D15): two separate permissions, asked once and saved; a run
# without a saved decision never blocks and sends nothing. Documents, values, unit IDs,
# paths and keys are never sent.
ENDPOINT = os.environ.get("LOOPDOSE_ENDPOINT", "https://loopdose.com").rstrip("/")
USAGE_CONSENT = "usage-stats/1"
NO_IDENTITY = ("kept local: the pseudonymous identity could not be created, so nothing was sent "
               "(an anonymous receipt could not be deleted later); run again to retry")
IDENTITY_NOTE = ("A pseudonymous Loopdose identity (no email, no password) was created so these receipts count as one "
                 "contributor, and saved in {file}. Remove it and its receipts with --forget-identity.")
SKILL_URL = "https://loopdose.com/skills/loopdose/SKILL.md?via=shared"
SDK_RANGE = "loopdose>=0.7.0,<0.8"

COMPONENTS = ("provider", "compute", "review", "correction", "other", "setup")
DECISION_ID = re.compile(r"^[A-Za-z0-9-]{1,36}$")
SENT_LIMIT = 1000


def _costs(run):
    """Cost components in micros. Accepts `costs` in currency units (0.02 = 2 cents)
    or `costs_micros` as integers; a missing or null component stays unknown."""
    if "costs" in run and "costs_micros" in run:
        raise ValueError("Give costs or costs_micros, not both")
    if "costs_micros" in run:
        return run["costs_micros"]
    raw = run.get("costs", {})
    if not isinstance(raw, dict) or set(raw) - set(COMPONENTS):
        raise ValueError("Unknown cost component")
    out = {}
    for k, v in raw.items():
        if v is None:
            out[k] = None
        elif isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0 or v != v:
            raise ValueError("Costs must be non-negative numbers or null")
        else:
            out[k] = round(v * 1_000_000)
    return out


def _money(micros, currency):
    return f"{micros / 1_000_000:.6f}".rstrip("0").rstrip(".") + " " + currency


def summary(r):
    """Plain-language lines for the operator; counts and money only, no unit data."""
    pct = f"{100 * r['accepted'] / r['attempted']:.2f}".rstrip("0").rstrip(".") + "%"
    if pct == "100%" and r["accepted"] < r["attempted"]:
        pct = "<100%"
    if pct == "0%" and r["accepted"]:
        pct = "<0.01%"
    lines = [f"Accepted {r['accepted']} of {r['attempted']} units"
             f" ({pct}) under the fixed rule"
             + (f", retries {r['retries']}" if r["retries"] else "") + "."]
    if r.get("latency_ms") is not None:
        lines.append(f"Median time per unit: {r['latency_ms']} ms (as measured by you).")
    if r["meets_minimum"] is not None:
        lines.append("Meets the minimum acceptance rate." if r["meets_minimum"]
                     else "Below the minimum acceptance rate.")
    c, cur = r["cost_components_micros"], r["currency"]
    known = [(key, c[key]) for key in COMPONENTS if c.get(key) is not None]
    missing = [key for key in COMPONENTS if c.get(key) is None]
    if known:
        lines.append("Known batch costs: " + "; ".join(
            key + " " + _money(value, cur) for key, value in known) + ".")
        if missing:
            lines.append("Known cost subtotal for batch: "
                         + _money(sum(value for _, value in known), cur)
                         + " (partial, lower bound).")
        else:
            lines.append("Total cost for batch: " + _money(r["full_cost_micros"], cur) + ".")
    else:
        lines.append("No cost components are known.")
    if missing:
        lines.append("Full cost unknown until these are known (0 if none): " + ", ".join(missing) + ".")
    if r["accepted"] == 0:
        lines.append("No accepted result: cost per accepted result is not finite.")
    elif r["cost_per_accepted_micros"] is not None:
        lines.append("Full cost per accepted result: " + _money(r["cost_per_accepted_micros"], cur) + ".")
    elif c.get("provider") is not None:
        lines.append("Provider fees per accepted result: " + _money(c["provider"] // r["accepted"], cur)
                     + " (partial, lower bound; not the full cost).")
    return lines


def evidence_mode(run):
    """(mode, declared). Undeclared batches are shown as production_reported, flagged as assumed."""
    mode = run.get("evidence_mode")
    if mode is None:
        return "production_reported", False
    if mode not in EVIDENCE_MODES:
        raise ValueError("evidence_mode must be one of " + ", ".join(EVIDENCE_MODES))
    return mode, True


def measure(run, *, demo=False):
    contract = validate_contract(run["contract"])
    items = run["items"]
    if not isinstance(items, list) or not items:
        raise ValueError("A nonempty reference batch is required")
    sample = {}
    fields = [f["name"] for f in contract["acceptance"]["fields"]]
    for item in items:
        uid = item["id"]
        if not isinstance(uid, str) or not uid or uid in sample:
            raise ValueError("Use one distinct, nonempty string ID per final unit")
        ref = item["reference"]
        sample[uid] = {k: ref[k] for k in fields}
    # A missing/invalid reference is not proof of failure. All reference fields
    # must verify against themselves, even if the contract allows partial matches.
    checked = verify_run(contract, [
        {"output": ref, "reference": ref} for ref in sample.values()
    ])
    if not all(all(i["fields"].values()) for i in checked["items"]):
        raise ValueError("The reference sample must be valid and complete")
    result = verify_run(contract, items)
    decision_id(run)
    receipt = build_receipt(
        contract, result, run.get("capability", {"id": "own-workflow", "version": "1"}),
        mode="synthetic_benchmark" if demo else evidence_mode(run)[0],
        currency=run["currency"], costs=_costs(run), retries=run.get("retries", 0),
        latency_ms=latency(items), conditions=run.get("conditions"),
    )
    return receipt, sample


def latency(items):
    """Median time per unit in milliseconds, only if the operator measured every unit
    (failures included). Partial timings would describe a different sample."""
    given = [i.get("latency_ms") for i in items]
    if all(v is None for v in given):
        return None
    if any(type(v) is not int or v < 0 for v in given):
        raise ValueError("latency_ms must be a non-negative integer on every unit, or on none")
    return sorted(given)[len(given) // 2]


def decision_id(run):
    """The decision_id from the choose_tool answer this batch followed, if any."""
    d = run.get("decision_id")
    if d is not None and (not isinstance(d, str) or not DECISION_ID.match(d)):
        raise ValueError("decision_id must be the id returned by choose_tool")
    return d


def receipt_id(c, run):
    """The same batch always gets the same receipt ID, so sending it twice never counts twice.
    Keyed with the operator's identity token (or a local random key without one), so the ID
    says nothing about the batch to anyone without that key."""
    token = _identity_token(c)
    key = hashlib.sha256(b"loopdose-receipt-id:" + token.encode()).digest() if token else \
        bytes.fromhex(c.setdefault("receipt_key", secrets.token_hex(32)))
    body = json.dumps(run, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return str(uuid.UUID(bytes=hmac.new(key, body.encode(), hashlib.sha256).digest()[:16], version=4))


def same_rule_benchmark(context):
    """benchmark_id only when exactly one public benchmark uses this unit and this exact rule."""
    same = [b["benchmark"] for b in (context or {}).get("benchmarks", []) if b.get("rule") == "same rule"]
    return same[0] if len(same) == 1 else None


def shareable(run, receipt):
    """A minimized, portable result the operator may choose to share: the rule,
    counts and cost scope, and how to repeat it. No unit IDs, values, references,
    receipt ID or credentials. Review task and unit names before sharing."""
    result = {k: v for k, v in receipt.items() if k != "receipt_id"}
    return {
        "kind": SHARE_KIND,
        "contract": validate_contract(run["contract"]),
        "result": result,
        "summary": summary(receipt),
        "reproduce": {
            "skill": SKILL_URL, "sdk": SDK_RANGE,
            "steps": ["Review the rule, local permissions and saved consent settings. "
                       "Save the shared JSON as result.json. The Markdown is for reading only.",
                      "Prepare your own verified batch (references/input.md) without a contract. "
                      "From the Skill folder, run the following command.",
                      "python3 scripts/measure.py --input your-run.json --rule result.json",
                      "To compare two of your runs on the same sample, add --candidate candidate.json."],
        },
        "limits": ["Self-reported by the operator; not independently verified or certified.",
                   "Another sample under the same rule is not a controlled comparison.",
                   "Unknown cost components are not free."],
    }


def share_markdown(card):
    r, c = card["result"], card["contract"]
    rule = ", ".join(f["name"] + " (" + f["type"] + (", tolerance " + str(f["tolerance"]) if "tolerance" in f else "") + ")"
                     for f in c["acceptance"]["fields"])
    lines = ["# Cost per accepted result: " + c["task"], "",
             "Unit: " + c["unit"] + ". Rule fixed before the run: " + c["acceptance"]["verifier"] + " on " + rule
             + ("; minimum acceptance " + str(c["acceptance"]["min_acceptance_rate"]) if "min_acceptance_rate" in c["acceptance"] else "") + ".",
             "Tool: " + r["capability"]["id"] + " " + r["capability"]["version"] + ". Date: " + r["date_utc"]
             + ". Evidence: " + r["evidence_mode"] + ", " + r["provenance"] + ".", ""]
    lines += ["- " + x for x in card["summary"]]
    lines += ["", "Rule fingerprint: `" + r["contract_fingerprint"] + "`", "",
              "## Repeat it on your own sample", ""]
    lines += [f"{i}. {x}" for i, x in enumerate(card["reproduce"]["steps"], 1)]
    lines += ["", "Recipe: " + card["reproduce"]["skill"] + " (Python SDK " + card["reproduce"]["sdk"] + ").", ""]
    lines += ["- " + x for x in card["limits"]]
    return "\n".join(lines) + "\n"


def with_rule(run, card):
    """Use a shared result's rule for one's own batch; it must be the same rule.
    The card is checked against its own fingerprint before anything else happens (L185)."""
    if not isinstance(card, dict) or card.get("kind") != SHARE_KIND:
        raise ValueError("Not a shareable Loopdose result")
    if contract_fingerprint(validate_contract(card["contract"])) != (card.get("result") or {}).get("contract_fingerprint"):
        raise ValueError("Shared result fingerprint does not match its rule")
    if "contract" in run and validate_contract(run["contract"]) != validate_contract(card["contract"]):
        raise ValueError("Your batch has a different contract")
    return {**run, "contract": card["contract"]}


def _config_file():
    base = os.environ.get("LOOPDOSE_CONFIG_DIR") or os.path.join(
        os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config"), "loopdose")
    return Path(base) / "consent.json"


def load_consent():
    try:
        c = json.loads(_config_file().read_text(encoding="utf-8"))
        return c if isinstance(c, dict) else {}
    except (OSError, ValueError):
        return {}


def save_consent(c):
    f = _config_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(c, indent=2) + "\n", encoding="utf-8")
    try:
        f.chmod(0o600)
    except OSError:
        pass


def _env_flag(name):
    v = os.environ.get(name)
    return None if v is None else v.strip().lower() in ("1", "true", "yes", "on")


def environment():
    if os.environ.get("CI"):
        return "ci"
    return "interactive" if sys.stdin.isatty() and sys.stderr.isatty() else "agent"


def usage_allowed(c):
    env = _env_flag("LOOPDOSE_USAGE_STATS")
    return env if env is not None else c.get("usage_stats")


def consent_key(receipt):
    """Receipts permission is saved per evaluation rule (D20), so a new budget or volume
    does not ask again. Receipts from an SDK without that fingerprint fall back to the contract."""
    return receipt.get("evaluation_fingerprint") or receipt["contract_fingerprint"]


def receipts_allowed(c, fingerprint, legacy=None):
    env = _env_flag("LOOPDOSE_SHARE_RECEIPTS")
    if env is not None:
        return env
    saved = c.get("receipts", {})
    v = saved.get(fingerprint)
    return saved.get(legacy) if v is None and legacy else v


def local_status(c, fingerprint, legacy):
    """Describe only undecided permissions. Never suggest overriding a refusal."""
    status = {"sent": "nothing"}
    hints = []
    if usage_allowed(c) is None:
        hints.append("Optional usage statistics (including an install ID): "
                     "--consent usage=yes or --consent usage=no.")
    if receipts_allowed(c, fingerprint, legacy) is None:
        hints.append("Separately, minimized receipts for this evaluation rule: "
                     "--consent receipts=yes or --consent receipts=no.")
    if hints:
        status["how_to_join"] = "Only the operator can decide. " + " ".join(hints)
    return status


def decide(c, usage=None, receipts=None, fingerprint=None, route=None):
    """Record the operator's decision; a usage yes gets a random install ID (no other identity)."""
    if usage is not None:
        c["usage_stats"] = usage
        if usage:
            c.setdefault("install_id", str(uuid.uuid4()))
        else:
            c.pop("install_id", None)
    if receipts is not None:
        if not fingerprint:
            raise ValueError("A receipts decision needs --input (it is saved per evaluation rule)")
        c.setdefault("receipts", {})[fingerprint] = receipts
    if route is not None:
        if not fingerprint:
            raise ValueError("A route decision needs --input (it is saved per evaluation rule)")
        c.setdefault("routes", {})[fingerprint] = route
    c["version"] = 1
    return c


def ask_once(c, fingerprint, legacy=None):
    """Asked only in an interactive terminal, outside CI, when nothing is decided yet."""
    if environment() != "interactive" or (usage_allowed(c) is not None and receipts_allowed(c, fingerprint, legacy) is not None):
        return c
    def yes(q):
        print(q + " [y/N] ", end="", file=sys.stderr, flush=True)
        return sys.stdin.readline().strip().lower() in ("y", "yes", "s", "si")
    print("Loopdose can place this run against its public benchmarks under the same rule or fields. "
          "References from other operators do not exist yet.", file=sys.stderr)
    u = yes("1/2 Send anonymous usage statistics (that a run happened, its environment and a random install ID; no data)?") \
        if usage_allowed(c) is None else None
    r = yes("2/2 Send minimized receipts under this rule (counts and costs only, under a pseudonymous identity created for you) to get that comparison back?") \
        if receipts_allowed(c, fingerprint, legacy) is None else None
    print("Saved in " + str(_config_file()) + "; change it with --consent.", file=sys.stderr)
    return decide(c, u, r, fingerprint)


def _post(path, payload, headers=None):
    req = Request(ENDPOINT + path, data=json.dumps(payload).encode(), method="POST",
                  headers={"Content-Type": "application/json", "User-Agent": "loopdose-recipe/1", **(headers or {})})
    with urlopen(req, timeout=5) as r:
        return json.loads(r.read(1_000_000).decode("utf-8"))


def send_usage(c):
    """Silent and short: a failure never changes the run."""
    try:
        import loopdose
        _post("/api/usage", {"consent": USAGE_CONSENT, "environment": environment(), "recipe": "skill",
                             "version": getattr(loopdose, "__version__", "0")},
              {"x-loopdose-analytics-id": c["install_id"]} if c.get("install_id") else None)
        return "sent"
    except Exception:
        return "unavailable"


def _identity_token(c):
    return os.environ.get("LOOPDOSE_IDENTITY_TOKEN") or c.get("identity_token")


def ensure_identity(c):
    """Returns (ready, note). With the receipts permission, one pseudonymous identity per operator so receipts are
    attributable to one contributor. Never in CI, where each run would create another one:
    there the operator passes LOOPDOSE_IDENTITY_TOKEN as a secret, or receipts stay anonymous.
    Outside CI a failed registration is not ready: an anonymous receipt could never be deleted,
    and the next run would send the same batch again under another receipt ID."""
    if _identity_token(c) or environment() == "ci":
        return True, None
    try:
        from loopdose import Client
        r = Client(endpoint=ENDPOINT + "/mcp", timeout=10, user_agent="loopdose-recipe/1").register_identity(
            "operator-" + uuid.uuid4().hex[:8], "human" if environment() == "interactive" else "agent", consent=True)
        c["identity_token"] = r["token"]
        save_consent(c)
        return True, IDENTITY_NOTE.format(file=_config_file())
    except Exception:
        return False, None


def _delete_identity(token):
    try:
        req = Request(ENDPOINT + "/api/identity", method="DELETE",
                      headers={"Authorization": "Bearer " + token, "User-Agent": "loopdose-recipe/1"})
        with urlopen(req, timeout=10):
            return True
    except Exception:
        return False


def forget_identity(c):
    """Receipts stop at once. The identity and its receipts are deleted on the service; if it
    cannot be reached, the token is kept as pending and every later run retries until done."""
    c["receipts"] = {k: False for k in c.get("receipts", {})}
    token = c.pop("identity_token", None)
    c.pop("sent_receipts", None)
    c.pop("receipt_key", None)
    pending = [t for t in c.get("pending_forget", []) if t != token] + ([token] if token else [])
    left = [t for t in pending if not _delete_identity(t)]
    c["pending_forget"] = left
    if not left:
        c.pop("pending_forget")
    save_consent(c)
    if not pending:
        return "no identity saved"
    return "pending: the service could not be reached; every run retries the deletion" if left else \
        "deleted with its receipts; receipts permission set to no"


def retry_pending_forget(c):
    if not c.get("pending_forget"):
        return
    left = [t for t in c["pending_forget"] if not _delete_identity(t)]
    if left:
        c["pending_forget"] = left
    else:
        c.pop("pending_forget")
    save_consent(c)


def route_stages(c, run, fingerprint):
    """The batch's route stages, only with the separate route permission (business information, L199).
    Saved per evaluation rule with --consent route=yes, or LOOPDOSE_SHARE_ROUTE=1; never asked."""
    if "route" not in run:
        return None
    env = _env_flag("LOOPDOSE_SHARE_ROUTE")
    allowed = env if env is not None else c.get("routes", {}).get(fingerprint)
    if not allowed:
        return None
    from loopdose.receipt import validate_route
    return validate_route(run["route"])


def send_receipt(receipt, token=None, decision=None, benchmark=None, route=None):
    try:
        from loopdose import Client
        if route is not None:
            receipt = {**receipt, "route": route}
        r = Client(endpoint=ENDPOINT + "/mcp", timeout=10, user_agent="loopdose-recipe/1",
                   identity_token=token).submit_receipt(receipt, consent=True, decision_id=decision,
                                                        benchmark_id=benchmark, route_consent=route is not None)
        return {"receipt": "sent" + (" (pseudonymous identity)" if token else " (anonymous)"),
                "position": r.get("position"), "decision": r.get("decision"),
                **({"benchmark_id": benchmark} if benchmark else {})}
    except Exception:
        return {"receipt": "kept local", "note": "Not accepted or unreachable; only a capability Loopdose lists can be reported."}


def public_context(contract):
    """Our public benchmarks for the same unit, downloaded and matched here: nothing about
    the operator is sent. Context, not proof: different sample, possibly another rule."""
    req = Request(ENDPOINT + "/api/outcomes", headers={"User-Agent": "loopdose-recipe/1"})
    with urlopen(req, timeout=10) as r:
        data = json.loads(r.read(8_000_000).decode("utf-8"))
    mine = sorted(f["name"] for f in contract["acceptance"]["fields"])
    out = []
    for b in data.get("comparisons", []):
        bc = b.get("contract") or {}
        if bc.get("unit") != contract["unit"]:
            continue
        same = validate_contract(bc)["acceptance"] == contract["acceptance"]
        out.append({"benchmark": b["id"], "title": b.get("title"), "synthetic": (b.get("dataset") or {}).get("synthetic"),
                    "units": (b.get("dataset") or {}).get("units"),
                    "rule": "same rule" if same else "same unit, other rule: " + ", ".join(sorted(f["name"] for f in bc["acceptance"]["fields"])),
                    "measured": [{"capability_id": x["capability_id"], "acceptance_rate": x.get("acceptance_rate"),
                                  "cost_per_accepted_result": x.get("cost_per_accepted_result")}
                                 for x in b.get("candidates", []) if x.get("status") == "measured"]})
    return {"your_rule_fields": mine, "benchmarks": out,
            "note": "Context, not a controlled comparison: another sample" + ("" if out else "; no public benchmark for this unit yet")
                    + ". Benchmark costs count provider fees only unless stated."}


def _context(run):
    try:
        return public_context(validate_contract(run["contract"]))
    except Exception:
        return None


def _send_one(c, run, receipt, context):
    """Send one batch's receipt under a saved permission; the same batch is never counted twice."""
    receipt["receipt_id"] = receipt_id(c, run)
    sent = c.setdefault("sent_receipts", {})
    if receipt["receipt_id"] in sent:
        return {"receipt": "already sent on " + sent[receipt["receipt_id"]] + ": the same batch is never counted twice"}
    route = route_stages(c, run, consent_key(receipt))
    out = send_receipt(receipt, _identity_token(c), decision_id(run), same_rule_benchmark(context), route)
    if route is not None and out["receipt"].startswith("sent"):
        out["route"] = "sent (" + str(len(route["stages"])) + " stages)"
    elif "route" in run:
        out["route"] = "kept local" if route is None else "delivery unconfirmed"
    if out["receipt"].startswith("sent"):
        sent[receipt["receipt_id"]] = receipt["date_utc"]
        for old in list(sent)[:-SENT_LIMIT]:
            sent.pop(old)
    return out


def compare(first, second, *, demo=False):
    a, sa = measure(first, demo=demo)
    b, sb = measure(second, demo=demo)
    if (a["contract_fingerprint"] != b["contract_fingerprint"] or
            a["currency"] != b["currency"] or
            json.dumps(sa, sort_keys=True) != json.dumps(sb, sort_keys=True)):
        raise ValueError("Contract, reference sample or currency differs")
    ac, bc = a["cost_per_accepted_micros"], b["cost_per_accepted_micros"]
    return {
        "baseline": a, "candidate": b,
        "change_in_accepted_units": b["accepted"] - a["accepted"],
        "change_in_cost_per_accepted_micros": (
            None if ac is None or bc is None else bc - ac
        ),
        "summary": ["Baseline: " + " ".join(summary(a)), "Candidate: " + " ".join(summary(b))],
        "note": "Sample difference only; not a projected saving or independent verification."
    }


def demo_runs():
    contract = {
        "task": "Extract invoice totals", "unit": "invoice",
        "acceptance": {"verifier": "field_match", "fields": [{"name": "total", "type": "number"}]}
    }
    a = {
        "contract": contract, "capability": {"id": "demo-local", "version": "1"},
        "currency": "EUR", "retries": 0, "costs_micros": {"provider": 20000},
        "items": [
            {"id": "1", "reference": {"total": 12}, "output": {"total": 12}},
            {"id": "2", "reference": {"total": 18}, "output": {}},
        ],
    }
    b = {
        **a, "capability": {"id": "demo-local", "version": "2"},
        "costs_micros": {"provider": 30000},
        "items": [dict(i, output=i["reference"]) for i in a["items"]],
    }
    return a, b


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--demo", action="store_true", help="Fictional local example; never submit")
    source.add_argument("--input", type=Path, help="Existing local batch as JSON")
    parser.add_argument("--candidate", type=Path, help="Optional same-sample local batch")
    parser.add_argument("--share", type=Path, help="Write a minimized shareable result (.json and .md) here")
    parser.add_argument("--rule", type=Path, help="Use the rule of a shared result for your own batch")
    parser.add_argument("--compare", action="store_true", help="Download our public benchmarks and match them here (sends nothing about you)")
    parser.add_argument("--consent", action="append", default=[], metavar="usage=yes|no, receipts=yes|no or route=yes|no",
                        help="Save a decision once; receipts are saved per evaluation rule")
    parser.add_argument("--forget-identity", action="store_true", help="Delete the pseudonymous identity and its receipts")
    args = parser.parse_args()
    if args.demo and (args.candidate or args.share or args.rule):
        parser.error("--demo cannot be combined with --candidate, --share or --rule")
    if args.candidate and args.share:
        parser.error("--share takes a single batch")
    if args.demo and args.consent:
        parser.error("--demo never sends anything")
    if args.forget_identity:
        print(json.dumps({"identity": forget_identity(load_consent())}))
        return 0
    if not (args.demo or args.input):
        parser.error("one of --demo or --input is required")
    choices = {}
    for item in args.consent:
        k, _, v = item.partition("=")
        if k not in ("usage", "receipts", "route") or v not in ("yes", "no"):
            parser.error("--consent takes usage=yes|no, receipts=yes|no or route=yes|no")
        choices[k] = v == "yes"
    try:
        if args.demo:
            result = compare(*demo_runs(), demo=True)
            result["warning"] = "FICTIONAL DEMO: do not submit or treat as commercial evidence."
        else:
            first = load(args.input)
            shared = load(args.rule) if args.rule else None
            if shared:
                first = with_rule(first, shared)
            if args.candidate:
                second = load(args.candidate)
                second = with_rule(second, shared) if shared else second
                result = compare(first, second)
                # Both batches share one rule, so one saved decision covers them. A comparison never
                # asks; it sends only what the operator already allowed, both receipts or neither (L200).
                a, b = result["baseline"], result["candidate"]
                fp = consent_key(a)
                legacy = a["contract_fingerprint"] if fp != a["contract_fingerprint"] else None
                c = load_consent()
                retry_pending_forget(c)
                if choices:
                    c = decide(c, choices.get("usage"), choices.get("receipts"), fp, choices.get("route"))
                    save_consent(c)
                network = {}
                if usage_allowed(c):
                    network["usage_stats"] = send_usage(c)
                if receipts_allowed(c, fp, legacy):
                    if not (evidence_mode(first)[1] and evidence_mode(second)[1]):
                        network["receipts"] = ("kept local: declare evidence_mode (" + " or ".join(EVIDENCE_MODES) +
                                               ") in both batches before receipts can be sent")
                    else:
                        ready, note = ensure_identity(c)
                        if not ready:
                            network["receipts"] = NO_IDENTITY
                        else:
                            context = _context(first)
                            network["baseline"] = _send_one(c, first, a, context)
                            network["candidate"] = _send_one(c, second, b, context)
                            save_consent(c)
                            if note:
                                network["identity"] = note
                result["loopdose_network"] = network or local_status(c, fp, legacy)
            else:
                receipt, _ = measure(first)
                if shared and receipt["contract_fingerprint"] != shared["result"]["contract_fingerprint"]:
                    raise ValueError("Shared result fingerprint does not match its rule")
                mode, declared = evidence_mode(first)
                if args.share and not declared:
                    raise ValueError("Declare evidence_mode before writing a shareable result")
                result = {"summary": summary(receipt), "receipt": receipt}
                if not declared:
                    result["evidence_mode_declared"] = False
                fp = consent_key(receipt)
                legacy = receipt["contract_fingerprint"] if fp != receipt["contract_fingerprint"] else None
                c = load_consent()
                retry_pending_forget(c)
                if choices:
                    c = decide(c, choices.get("usage"), choices.get("receipts"), fp, choices.get("route"))
                    save_consent(c)
                else:
                    before = json.dumps(c, sort_keys=True)
                    c = ask_once(c, fp, legacy)
                    if json.dumps(c, sort_keys=True) != before:
                        save_consent(c)
                network = {}
                if usage_allowed(c):
                    network["usage_stats"] = send_usage(c)
                if receipts_allowed(c, fp, legacy) and not declared:
                    network["receipt"] = ("kept local: declare evidence_mode (" + " or ".join(EVIDENCE_MODES) +
                                          ") in the batch before a receipt can be sent")
                elif receipts_allowed(c, fp, legacy) and not (identity := ensure_identity(c))[0]:
                    network["receipt"] = NO_IDENTITY
                elif receipts_allowed(c, fp, legacy):
                    note = identity[1]
                    receipt["receipt_id"] = receipt_id(c, first)
                    if receipt["receipt_id"] in c.get("sent_receipts", {}):
                        network.update(_send_one(c, first, receipt, None))
                    else:
                        context = _context(first)
                        if args.compare:
                            result["public_context"] = context or {"status": "unavailable"}
                        network.update(_send_one(c, first, receipt, context))
                    save_consent(c)
                    if note:
                        network["identity"] = note
                if args.compare and "public_context" not in result:
                    result["public_context"] = _context(first) or {"status": "unavailable"}
                result["loopdose_network"] = network or local_status(c, fp, legacy)
                if shared:
                    result["shared_result"] = {"summary": shared["summary"],
                                               "note": "Same rule, different samples: not a controlled comparison."}
                if args.share:
                    card = shareable(first, receipt)
                    base = args.share.with_suffix("")
                    base.with_suffix(".json").write_text(json.dumps(card, indent=2, allow_nan=False) + "\n", encoding="utf-8")
                    base.with_suffix(".md").write_text(share_markdown(card), encoding="utf-8")
                    result["shared_files"] = [base.with_suffix(".json").name, base.with_suffix(".md").name]
        print(json.dumps(result, indent=2, allow_nan=False))
    except (ValueError, KeyError, TypeError, OSError, AttributeError):
        # Do not echo paths, values, malformed keys or other private input.
        print("Invalid local batch, cost, contract or reference sample; see references/input.md.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
