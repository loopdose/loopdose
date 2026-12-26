"""trace(client): record what each call to a provider cost and whether its
result passed your rule. Metadata only, on your machine.

    import loopdose
    t = loopdose.trace(mistral_client, provider="mistral", contract=contract,
                       cost_per_call=0.001, currency="USD", methods=["ocr.process"])
    res = t.client.ocr.process(...)          # same client, same calls
    t.verify(t.last, output={...}, reference={...})   # field_match under your contract
    print(t.report())                         # spend, what failed the rule, cost per accepted

What is kept per call: method name, provider, latency, error class, cost and
the verdict. Never arguments, documents, outputs or error messages. Nothing is
sent anywhere: the report is local. If you pass an OpenTelemetry tracer (or
otel=True with opentelemetry-api installed), each call becomes a span in YOUR
pipeline, and each verdict a `gen_ai.evaluation.result` event (see
docs/otel-receipt.md). Sharing a receipt with Loopdose stays a separate,
explicit step (Client.submit_outcome_receipt).
"""
import csv
import datetime
import hashlib
import inspect
import io
import json
import re
import time

from .receipt import build_receipt, contract_fingerprint
from .verify import ContractError, validate_contract, verify_run

REPORT_VERSION = "loopdose.trace-report/0.2"
_DECISION = re.compile(r"^[A-Za-z0-9-]{1,36}$")
FEES_ONLY = ("Provider fees only: compute, review and correction are not included, "
             "so cost per accepted is a lower bound, not the full cost.")
_CSV_FIELDS = ("call", "method", "provider", "ok", "error_type", "latency_ms", "cost_micros",
               "accepted", "acceptance", "signal", "supersedes", "superseded_by")
EVAL_EVENT = "gen_ai.evaluation.result"
_PLAIN = (str, bytes, int, float, bool, type(None), tuple, list, dict, set)


def evaluation_name(contract):
    """Name of the evaluation for one Task Contract: stable, content-free."""
    return "loopdose.contract." + contract_fingerprint(contract)[7:19]


def _input_key(args, kwargs):
    """Local-only fingerprint of the call inputs, to notice the same input again.
    Never stored in records, reports, receipts or spans."""
    h = hashlib.sha256()
    try:
        for a in list(args) + [kwargs[k] for k in sorted(kwargs)]:
            h.update(a if isinstance(a, (bytes, bytearray)) else repr(a).encode("utf-8", "replace"))
            h.update(b"\x00")
    except Exception:
        return None
    return h.hexdigest()


class TraceSession:
    """Share one session between tracers of different providers to notice a switch:
    the same input sent to another provider means the first result was not used."""

    def __init__(self):
        self._seen = {}  # input key -> (tracer, record)

    def _saw(self, tracer, rec, key):
        prev = self._seen.get(key)
        self._seen[key] = (tracer, rec)
        return prev


def _micros(x):
    if x is None:
        return None
    if isinstance(x, bool) or not isinstance(x, (int, float)) or x < 0:
        raise ContractError("Cost must be a non-negative number or None")
    return round(x * 1_000_000)


class _Node:
    """Stands in for the client or any object reached from it."""

    def __init__(self, target, tracer, path):
        object.__setattr__(self, "_ld_target", target)
        object.__setattr__(self, "_ld_tracer", tracer)
        object.__setattr__(self, "_ld_path", path)

    def __getattr__(self, name):
        value = getattr(self._ld_target, name)
        if name.startswith("_") or isinstance(value, _PLAIN):
            return value
        return _Node(value, self._ld_tracer, self._ld_path + "." + name if self._ld_path else name)

    def __setattr__(self, name, value):
        setattr(self._ld_target, name, value)

    def __call__(self, *args, **kwargs):
        return self._ld_tracer._call(self._ld_target, self._ld_path, args, kwargs)

    def __repr__(self):
        return "<traced %r>" % (self._ld_target,)


class Tracer:
    def __init__(self, client, provider, contract=None, capability=None, cost_per_call=None, cost=None,
                 currency="USD", methods=None, judge=None, tracer=None, otel=False, session=None,
                 infer=True, decision_id=None):
        if not isinstance(provider, str) or not 0 < len(provider) <= 80:
            raise ContractError("provider is required, e.g. 'mistral'")
        if decision_id is not None and (not isinstance(decision_id, str) or not _DECISION.match(decision_id)):
            raise ContractError("decision_id must be the id returned by choose_tool")
        self.decision_id = decision_id
        if currency not in ("EUR", "USD"):
            raise ContractError("Invalid currency")
        if cost is not None and not callable(cost):
            raise ContractError("cost must be callable(result) -> number or None")
        if judge is not None and not callable(judge):
            raise ContractError("judge must be callable(result) -> True, False or None")
        _micros(cost_per_call)
        self.contract = validate_contract(contract) if contract is not None else None
        self.provider, self.currency, self.capability = provider, currency, capability
        self._fixed, self._cost, self._judge = cost_per_call, cost, judge
        self.methods = set(methods) if methods else None
        self._otel = tracer
        if tracer is None and otel:
            try:
                from opentelemetry import trace as ot
            except ImportError as e:
                raise ContractError("otel=True needs: pip install opentelemetry-api") from e
            self._otel = ot.get_tracer("loopdose")
        if session is not None and not isinstance(session, TraceSession):
            raise ContractError("session must be a loopdose.TraceSession")
        self.session, self.infer = session, bool(infer)
        self._own = TraceSession()
        self.calls = []
        self.client = _Node(client, self, "")

    @property
    def last(self):
        return self.calls[-1] if self.calls else None

    # -- recording -------------------------------------------------------------
    def _call(self, fn, path, args, kwargs):
        if self.methods is not None and path not in self.methods:
            return fn(*args, **kwargs)
        rec = {"call": len(self.calls) + 1, "method": path, "provider": self.provider, "ok": None,
               "error_type": None, "latency_ms": None, "cost_micros": None, "accepted": None, "acceptance": None,
               "signal": None, "supersedes": None, "superseded_by": None}
        self.calls.append(rec)
        span = self._otel.start_span(path, attributes={"gen_ai.provider.name": self.provider,
                                                       "loopdose.method": path}) if self._otel else None
        rec["_span"] = span
        if self.infer:
            self._notice(rec, _input_key(args, kwargs))
        t0 = time.monotonic()
        try:
            res = fn(*args, **kwargs)
        except BaseException as e:
            self._finish(rec, span, t0, None, e)
            raise
        if inspect.isawaitable(res):
            return self._await(res, rec, span, t0)
        self._finish(rec, span, t0, res, None)
        return res

    async def _await(self, aw, rec, span, t0):
        try:
            res = await aw
        except BaseException as e:
            self._finish(rec, span, t0, None, e)
            raise
        self._finish(rec, span, t0, res, None)
        return res

    def _finish(self, rec, span, t0, res, err):
        rec["latency_ms"] = int((time.monotonic() - t0) * 1000)
        rec["ok"] = err is None
        rec["error_type"] = None if err is None else type(err).__name__[:80]
        try:
            rec["cost_micros"] = _micros(self._cost(res) if self._cost and err is None else self._fixed)
        except Exception:
            rec["cost_micros"] = None  # a broken cost function never breaks the call
        if err is not None:
            rec["accepted"], rec["acceptance"] = False, "explicit"  # an error is never an accepted result
        elif self._judge:
            try:
                verdict = self._judge(res)
            except Exception:
                verdict = None
            if verdict is not None:
                rec["accepted"], rec["acceptance"] = bool(verdict), "explicit"
        if span is not None:
            if rec["cost_micros"] is not None:
                span.set_attribute("loopdose.cost_micros", rec["cost_micros"])
                span.set_attribute("loopdose.currency", self.currency)
                if self.currency == "USD":
                    # Langfuse and Braintrust read this as dollars; never set it for another currency.
                    span.set_attribute("gen_ai.usage.cost", rec["cost_micros"] / 1e6)
            if err is not None:
                span.set_attribute("error.type", rec["error_type"])
            if rec["accepted"] is not None:
                span.add_event(EVAL_EVENT, self._eval_attrs(rec))
            span.end()
            rec["_span_done"] = True

    def _notice(self, rec, key):
        # Implicit signals, always marked inferred, only for calls with no verdict yet:
        # the same input again (retry) or sent to another provider (switch).
        if key is None:
            return
        prev = self._own._saw(self, rec, key)
        if self.session is not None:
            other = self.session._saw(self, rec, key)
            if other is not None and other[0] is not self:
                prev = other
        if prev is None:
            return
        if prev[0] is self:
            if prev[1]["accepted"] is True:
                return  # running an accepted unit again is a new run, not a retry
            # A retry: the earlier call no longer stands for its unit. Its cost
            # still counts; it is a retry, not another unit.
            prev[1]["superseded_by"] = rec["call"]
            rec["supersedes"] = prev[1]["call"]
            signal = "retry"
        else:
            signal = "switch"
        if prev[1]["accepted"] is None and prev[1]["ok"]:
            prev[1]["signal"] = signal
            prev[0].mark(prev[1], False, inferred=True)

    def corrected(self, call):
        """A person had to correct this result: recorded as an inferred rejection."""
        rec = self.mark(call, False, inferred=True)
        rec["signal"] = "correction"
        return rec

    # -- verdicts --------------------------------------------------------------
    def mark(self, call, accepted, inferred=False):
        """Record your own verdict for a call (the record from .calls or .last)."""
        rec = self._rec(call)
        if rec["accepted"] is not None:
            raise ContractError("Call %d already has a verdict (one score per call)" % rec["call"])
        rec["accepted"], rec["acceptance"] = bool(accepted), "inferred" if inferred else "explicit"
        self._emit_late(rec)
        return rec

    def verify(self, call, output, reference):
        """Check one output against its reference with your contract's field_match rule."""
        if self.contract is None:
            raise ContractError("verify needs trace(..., contract=...)")
        v = verify_run(self.contract, [{"id": "1", "output": output, "reference": reference}])
        return self.mark(call, v["accepted"] == 1)

    def _rec(self, call):
        if isinstance(call, dict) and isinstance(call.get("call"), int):
            call = call["call"]
        if isinstance(call, int) and 1 <= call <= len(self.calls):
            return self.calls[call - 1]
        raise ContractError("Unknown call")

    def _eval_attrs(self, rec):
        a = {"gen_ai.evaluation.name": evaluation_name(self.contract) if self.contract else "loopdose.unscored_rule",
             "gen_ai.evaluation.score.value": 1.0 if rec["accepted"] else 0.0,
             "gen_ai.evaluation.score.label": "pass" if rec["accepted"] else "fail",
             "loopdose.acceptance": rec["acceptance"], "gen_ai.provider.name": self.provider}
        if self.contract:
            a["loopdose.contract_fingerprint"] = contract_fingerprint(self.contract)
        if rec["error_type"]:
            a["error.type"] = rec["error_type"]
        return a

    def _emit_late(self, rec):
        # The call span is already closed: the verdict goes in a short child span of
        # the same trace, so tools that read span events still see it.
        span = rec.get("_span")
        if self._otel is None or span is None:
            return
        try:
            from opentelemetry import trace as ot
            child = self._otel.start_span("loopdose.evaluation", context=ot.set_span_in_context(span))
        except ImportError:  # a tracer without opentelemetry-api: no parent context
            child = self._otel.start_span("loopdose.evaluation")
        child.add_event(EVAL_EVENT, self._eval_attrs(rec))
        child.end()

    # -- outputs ---------------------------------------------------------------
    def records(self):
        """Per-call records without OpenTelemetry handles."""
        return [{k: v for k, v in r.items() if not k.startswith("_")} for r in self.calls]

    def _scope(self):
        # The receipt's population: every judged final call (one per unit) plus the
        # earlier attempts it retried, whose cost is part of that unit's cost.
        by = {r["call"]: r for r in self.calls}
        finals = [r for r in self.calls if r["accepted"] is not None and r["superseded_by"] is None]
        chain = []
        for r in finals:
            cur = r
            while cur is not None:
                chain.append(cur)
                cur = by.get(cur["supersedes"])
        costs = [r["cost_micros"] for r in chain]
        return {"finals": finals, "units": len(finals), "retries": len(chain) - len(finals),
                "accepted": sum(1 for r in finals if r["accepted"]),
                "provider_cost_micros": sum(costs) if chain and all(c is not None for c in costs) else None,
                "excluded_calls": len(self.calls) - len(chain)}

    def report(self, snapshot=None):
        """Local operator report, fit for an audit trail: what was bought, under which
        rule, whether it passed, what it cost, coverage and the alternative. Counts and
        costs only. snapshot: a choose_tool snapshot you already have (offline) to name a
        cheaper measured option; none is invented without it."""
        rs = self.records()
        costs = [r["cost_micros"] for r in rs]
        known = all(c is not None for c in costs) and bool(rs)
        spend = sum(costs) if known else None
        acc = sum(1 for r in rs if r["accepted"] is True)
        rej = sum(1 for r in rs if r["accepted"] is False)
        wasted = sum(r["cost_micros"] for r in rs if r["accepted"] is False) if known else None
        lat = sorted(r["latency_ms"] for r in rs if r["latency_ms"] is not None)
        per_acc = None if spend is None or acc == 0 or acc + rej < len(rs) else spend // acc
        scope = self._scope()
        retries = sum(1 for r in rs if r["superseded_by"] is not None)
        rule = None
        if self.contract:
            a = self.contract["acceptance"]
            rule = {"verifier": a.get("verifier"), "fields": [f["name"] for f in a.get("fields", [])],
                    "min_acceptance_rate": a.get("min_acceptance_rate")}
        note = "Measured on your calls only, on your machine. Nothing was sent to Loopdose."
        if per_acc is None:
            note += " Cost per accepted needs every cost known and every call judged."
        elif spend is not None:
            note += " " + FEES_ONLY
        if scope["excluded_calls"]:
            note += " %d unjudged call(s) are left out of the receipt." % scope["excluded_calls"]
        out = {
            "kind": REPORT_VERSION, "generated_on": datetime.datetime.now(datetime.timezone.utc).date().isoformat(),
            "decision_id": self.decision_id, "provider": self.provider, "capability": self.capability,
            "currency": self.currency,
            "contract_fingerprint": contract_fingerprint(self.contract) if self.contract else None, "rule": rule,
            "calls": len(rs), "errors": sum(1 for r in rs if r["ok"] is False),
            "units": len(rs) - retries, "retries": retries,
            "accepted": acc, "rejected": rej, "unjudged": len(rs) - acc - rej,
            "acceptance": {"explicit": sum(1 for r in rs if r["acceptance"] == "explicit"),
                           "inferred": sum(1 for r in rs if r["acceptance"] == "inferred")},
            "spend_micros": spend, "spend_on_rejected_micros": wasted, "cost_per_accepted_micros": per_acc,
            "cost_basis": "provider_fees_only" if spend is not None else None,
            "cost_per_accepted_is_lower_bound": per_acc is not None,
            "receipt_scope": {k: scope[k] for k in ("units", "retries", "accepted", "provider_cost_micros",
                                                     "excluded_calls")},
            "latency_ms": {"median": lat[len(lat) // 2], "max": lat[-1]} if lat else None,
            "alternative": None,
            "note": note,
        }
        if snapshot is not None:
            out["alternative"] = _alternative(snapshot, per_acc, self.currency, self.capability)
            if out["alternative"] is None:
                out["alternative_note"] = ("No cheaper option is named: none in the snapshot has a full measured cost "
                                           "in your currency (fees-only costs leave out compute and review).")
        return out

    def export(self, fmt="json", snapshot=None):
        """The report as text to keep or hand to an auditor: "json", "md" (summary) or
        "csv" (one row per call). Counts, costs and verdicts only: no inputs, outputs or secrets."""
        if fmt == "csv":
            buf = io.StringIO()
            w = csv.DictWriter(buf, fieldnames=_CSV_FIELDS, lineterminator="\n")
            w.writeheader()
            for r in self.records():
                w.writerow({k: r.get(k) for k in _CSV_FIELDS})
            return buf.getvalue()
        r = self.report(snapshot=snapshot)
        if fmt == "json":
            return json.dumps(r, indent=2, ensure_ascii=False)
        if fmt != "md":
            raise ContractError('fmt must be "json", "md" or "csv"')

        def money(m):
            return "unknown" if m is None else "%.6f %s" % (m / 1e6, r["currency"])
        rule = r["rule"] or {}
        lines = [
            "# Loopdose operator report", "",
            "| | |", "| --- | --- |",
            "| Date (UTC) | %s |" % r["generated_on"],
            "| Decision | %s |" % (r["decision_id"] or "not linked"),
            "| Provider / capability | %s / %s |" % (r["provider"], r["capability"] or "not set"),
            "| Rule | %s on %s, minimum %s |" % (rule.get("verifier") or "no contract",
                                              ", ".join(rule.get("fields") or []) or "-",
                                              rule.get("min_acceptance_rate") if rule.get("min_acceptance_rate") is not None else "not set"),
            "| Contract | %s |" % (r["contract_fingerprint"] or "none"),
            "| Calls / units / retries / errors | %d / %d / %d / %d |" % (r["calls"], r["units"], r["retries"], r["errors"]),
            "| Accepted / rejected / unjudged | %d / %d / %d |" % (r["accepted"], r["rejected"], r["unjudged"]),
            "| Verdicts explicit / inferred | %d / %d |" % (r["acceptance"]["explicit"], r["acceptance"]["inferred"]),
            "| Spend | %s |" % money(r["spend_micros"]),
            "| Spend on rejected | %s |" % money(r["spend_on_rejected_micros"]),
            "| Cost per accepted | %s%s |" % (money(r["cost_per_accepted_micros"]),
                                             " (lower bound)" if r["cost_per_accepted_is_lower_bound"] else ""),
            "| Alternative | %s |" % ((r["alternative"] or {}).get("capability_id") or "none named"),
            "", r["note"], "",
        ]
        return "\n".join(lines)

    def receipt(self, capability=None, version="custom"):
        """Outcome Receipt (counts and costs only) for the judged units, to share if you choose.
        One unit per final call; earlier attempts of the same input are retries, and their
        cost is part of the unit's cost. Unjudged calls are left out (see report()["receipt_scope"])."""
        if self.contract is None:
            raise ContractError("receipt needs trace(..., contract=...)")
        scope = self._scope()
        if not scope["finals"]:
            raise ContractError("No judged calls")
        cap = capability or self.capability
        if not cap:
            raise ContractError("receipt needs a capability id, e.g. 'mistral-ocr'")
        lat = sorted(r["latency_ms"] for r in scope["finals"] if r["latency_ms"] is not None)
        v = {"attempted": scope["units"], "accepted": scope["accepted"]}
        return build_receipt(self.contract, v, {"id": cap, "version": version}, mode="production_reported",
                             currency=self.currency, costs={"provider": scope["provider_cost_micros"]},
                             retries=scope["retries"], latency_ms=lat[len(lat) // 2] if lat else None)

def _alternative(snapshot, ours, currency, capability):
    opts = snapshot.get("options") if isinstance(snapshot, dict) else None
    if not isinstance(opts, list):
        raise ContractError("snapshot must be the snapshot object from choose_tool")
    best = None
    for o in opts:
        if not isinstance(o, dict) or o.get("capability_id") == capability or o.get("fits") is False:
            continue
        if o.get("currency") != currency or not isinstance(o.get("cost"), (int, float)):
            continue
        # Only a full cost can be called cheaper. A fees-only cost (a free tool still
        # costs compute and review) or a snapshot without a basis is never offered.
        basis = o.get("cost_basis")
        if not isinstance(basis, str) or not basis or "fees only" in basis.lower():
            continue
        micros = round(o["cost"] * 1_000_000)
        if ours is not None and micros >= ours:
            continue
        if best is None or micros < best["cost_per_accepted_micros"]:
            best = {"capability_id": o["capability_id"], "benchmark": o.get("benchmark"),
                    "acceptance_rate": o.get("acceptance_rate"), "cost_per_accepted_micros": micros,
                    "as_of": snapshot.get("as_of"),
                    "cost_basis": o.get("cost_basis"),
                    "basis": "published measurement under that benchmark's rule; check it matches yours with check_contract"}
    return best


def trace(client, provider, **kwargs):
    """Wrap a provider client. Use `.client` as you used the original. See Tracer."""
    return Tracer(client, provider, **kwargs)
