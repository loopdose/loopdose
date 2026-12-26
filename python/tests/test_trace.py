import asyncio
import unittest

import loopdose
from loopdose import ContractError, evaluation_name, trace

C = {"task": "Extract the total from an invoice", "unit": "invoice",
     "acceptance": {"verifier": "field_match", "fields": [{"name": "total", "type": "number"}]}}


class Ocr:
    def __init__(self):
        self.model = "ocr-1"

    def process(self, document, secret_arg=None):
        if document == "bad":
            raise TimeoutError("provider said: document secret-body failed")
        return {"text": "TOTAL 10.00 secret-body"}

    async def aprocess(self, document):
        return {"text": "async"}


class Client:
    def __init__(self):
        self.ocr = Ocr()
        self.name = "client"


class Span:
    def __init__(self, name, parent):
        self.name, self.parent, self.attrs, self.events, self.ended = name, parent, {}, [], False

    def set_attribute(self, k, v):
        self.attrs[k] = v

    def add_event(self, name, attrs):
        self.events.append((name, dict(attrs)))

    def end(self):
        self.ended = True

    # what opentelemetry-api needs to use this span as a parent
    def get_span_context(self):
        from opentelemetry.trace import SpanContext, TraceFlags
        return SpanContext(trace_id=1, span_id=id(self) & 0xFFFFFFFFFFFF, is_remote=False, trace_flags=TraceFlags(1))

    def is_recording(self):
        return not self.ended


class FakeTracer:
    def __init__(self):
        self.spans = []

    def start_span(self, name, attributes=None, context=None):
        s = Span(name, context)
        for k, v in (attributes or {}).items():
            s.set_attribute(k, v)
        self.spans.append(s)
        return s


class TraceTest(unittest.TestCase):
    def test_same_client_and_local_report(self):
        t = trace(Client(), "mistral", contract=C, cost_per_call=0.001, methods=["ocr.process"], capability="mistral-ocr")
        self.assertEqual(t.client.ocr.model, "ocr-1")
        self.assertEqual(t.client.ocr.process("doc1")["text"][:5], "TOTAL")
        t.verify(t.last, output={"total": "10.00"}, reference={"total": 10})
        t.client.ocr.process("doc2")
        t.verify(2, output={"total": 9}, reference={"total": 10})
        with self.assertRaises(TimeoutError):
            t.client.ocr.process("bad")
        r = t.report()
        self.assertEqual((r["calls"], r["accepted"], r["rejected"], r["errors"], r["unjudged"]), (3, 1, 2, 1, 0))
        self.assertEqual((r["spend_micros"], r["spend_on_rejected_micros"], r["cost_per_accepted_micros"]), (3000, 2000, 3000))
        self.assertIsNone(r["alternative"])

    def test_keeps_no_content(self):
        t = trace(Client(), "mistral", contract=C, cost_per_call=0.001)
        t.client.ocr.process("doc", secret_arg="secret-arg")
        with self.assertRaises(TimeoutError):
            t.client.ocr.process("bad")
        blob = str(t.records()) + str(t.report()) + str(t.receipt.__doc__)
        for s in ("secret", "TOTAL", "doc", "Extract the total"):
            self.assertNotIn(s, str(t.records()) + str(t.report()))
        self.assertEqual(t.records()[1]["error_type"], "TimeoutError")
        self.assertTrue(blob)

    def test_methods_filter_and_unknown_costs(self):
        t = trace(Client(), "mistral", methods=["ocr.process"])
        t.client.ocr.aprocess  # attribute access is not a call
        t.client.ocr.process("doc")
        r = t.report()
        self.assertEqual((r["calls"], r["spend_micros"], r["cost_per_accepted_micros"], r["unjudged"]), (1, None, None, 1))

    def test_async_and_judge(self):
        t = trace(Client(), "mistral", contract=C, cost=lambda res: 0.002, judge=lambda res: res["text"] == "async")
        self.assertEqual(asyncio.run(t.client.ocr.aprocess("doc")), {"text": "async"})
        self.assertEqual((t.last["accepted"], t.last["acceptance"], t.last["cost_micros"]), (True, "explicit", 2000))
        with self.assertRaises(ContractError):
            t.mark(t.last, False)  # one verdict per call

    def test_alternative_only_from_snapshot(self):
        t = trace(Client(), "mistral", contract=C, cost_per_call=0.01, currency="EUR", capability="mistral-ocr")
        t.client.ocr.process("doc")
        t.mark(1, True)
        snap = {"as_of": "2026-12-24", "options": [
            {"capability_id": "mistral-ocr", "cost": 0.001, "currency": "EUR", "fits": True},
            {"capability_id": "tesseract-ocr", "benchmark": "invoices-pdf-v1", "acceptance_rate": 1, "cost": 0.0, "currency": "EUR",
             "cost_basis": "provider fees only", "fits": True},
            {"capability_id": "no-basis", "cost": 0.0, "currency": "EUR", "fits": True},
            {"capability_id": "full-cost", "benchmark": "invoices-pdf-v1", "acceptance_rate": 1, "cost": 0.004, "currency": "EUR",
             "cost_basis": "full cost", "fits": True},
            {"capability_id": "usd-only", "cost": 0.0001, "currency": "USD", "cost_basis": "full cost", "fits": True}]}
        alt = t.report(snapshot=snap)["alternative"]
        self.assertEqual((alt["capability_id"], alt["cost_per_accepted_micros"]), ("full-cost", 4000))

    def test_fees_only_cost_is_never_cheaper(self):
        t = trace(Client(), "mistral", contract=C, cost_per_call=0.01, currency="EUR", capability="mistral-ocr")
        t.client.ocr.process("doc")
        t.mark(1, True)
        snap = {"as_of": "2026-12-26", "options": [
            {"capability_id": "tesseract-ocr", "cost": 0.0, "currency": "EUR", "cost_basis": "provider fees only", "fits": True},
            {"capability_id": "old-snapshot", "cost": 0.0, "currency": "EUR", "fits": True}]}
        r = t.report(snapshot=snap)
        self.assertIsNone(r["alternative"])
        self.assertIn("full measured cost", r["alternative_note"])

    def test_receipt_counts_judged_calls(self):
        t = trace(Client(), "mistral", contract=C, cost_per_call=0.001, capability="mistral-ocr")
        t.client.ocr.process("a")
        t.mark(1, True)
        t.client.ocr.process("b")  # unjudged: not in the receipt
        r = t.receipt(version="2512")
        self.assertEqual((r["attempted"], r["accepted"], r["cost_components_micros"]["provider"], r["evidence_mode"]),
                         (1, 1, 1000, "production_reported"))
        self.assertIsNone(r["full_cost_micros"])  # only the provider fee is known: no full cost is claimed

    def test_bad_input(self):
        with self.assertRaises(ContractError):
            trace(Client(), "")
        with self.assertRaises(ContractError):
            trace(Client(), "x", cost_per_call=-1)
        with self.assertRaises(ContractError):
            trace(Client(), "x").verify(1, {}, {})


try:
    import opentelemetry.trace  # noqa: F401
    HAVE_OTEL = True
except ImportError:
    HAVE_OTEL = False


@unittest.skipUnless(HAVE_OTEL, "opentelemetry-api not installed")
class OtelTest(unittest.TestCase):
    def test_span_and_evaluation_event(self):
        ft = FakeTracer()
        t = trace(Client(), "mistral", contract=C, cost_per_call=0.001, tracer=ft, judge=lambda r: True)
        t.client.ocr.process("doc")
        s = ft.spans[0]
        self.assertTrue(s.ended)
        self.assertEqual((s.name, s.attrs["gen_ai.provider.name"], s.attrs["loopdose.cost_micros"]), ("ocr.process", "mistral", 1000))
        name, a = s.events[0]
        self.assertEqual(name, "gen_ai.evaluation.result")
        self.assertEqual((a["gen_ai.evaluation.name"], a["gen_ai.evaluation.score.value"], a["gen_ai.evaluation.score.label"]),
                         (evaluation_name(C), 1.0, "pass"))
        self.assertTrue(a["loopdose.contract_fingerprint"].startswith("sha256:"))
        self.assertEqual((s.attrs["loopdose.currency"], s.attrs["gen_ai.usage.cost"]), ("USD", 0.001))

    def test_no_dollar_cost_for_euros(self):
        ft = FakeTracer()
        t = trace(Client(), "mistral", contract=C, cost_per_call=0.001, currency="EUR", tracer=ft)
        t.client.ocr.process("doc")
        self.assertEqual(ft.spans[0].attrs["loopdose.currency"], "EUR")
        self.assertNotIn("gen_ai.usage.cost", ft.spans[0].attrs)

    def test_late_verdict_goes_to_child_span(self):
        ft = FakeTracer()
        t = trace(Client(), "mistral", contract=C, tracer=ft)
        t.client.ocr.process("doc")
        t.verify(1, {"total": 9}, {"total": 10})
        child = ft.spans[1]
        self.assertEqual(child.name, "loopdose.evaluation")
        self.assertIsNotNone(child.parent)
        self.assertEqual(child.events[0][1]["gen_ai.evaluation.score.label"], "fail")
        self.assertTrue(child.ended)

    def test_error_span(self):
        ft = FakeTracer()
        t = trace(Client(), "mistral", tracer=ft)
        with self.assertRaises(TimeoutError):
            t.client.ocr.process("bad")
        s = ft.spans[0]
        self.assertEqual(s.attrs["error.type"], "TimeoutError")
        self.assertEqual(s.events[0][1]["gen_ai.evaluation.name"], "loopdose.unscored_rule")
        self.assertNotIn("secret", str(s.attrs) + str(s.events))

    def test_works_with_noop_global_tracer(self):
        t = trace(Client(), "mistral", contract=C, otel=True)
        t.client.ocr.process("doc")
        t.verify(1, {"total": 10}, {"total": 10})
        self.assertEqual(t.report()["accepted"], 1)


if __name__ == "__main__":
    unittest.main()


class DetectorTest(unittest.TestCase):
    def test_retry_same_input_is_inferred_rejection(self):
        t = trace(Client(), "mistral", contract=C)
        t.client.ocr.process("doc-a")
        t.client.ocr.process("doc-b")
        t.client.ocr.process("doc-a")  # retry: the first result was not good enough
        r = t.records()
        self.assertEqual((r[0]["accepted"], r[0]["acceptance"]), (False, "inferred"))
        self.assertEqual((r[1]["accepted"], r[2]["accepted"]), (None, None))

    def test_switch_provider_with_shared_session(self):
        s = loopdose.TraceSession()
        a = trace(Client(), "mistral", session=s)
        b = trace(Client(), "azure", session=s)
        a.client.ocr.process("doc-a")
        b.client.ocr.process("doc-a")  # same document sent elsewhere
        self.assertEqual((a.last["accepted"], a.last["acceptance"]), (False, "inferred"))
        self.assertIsNone(b.last["accepted"])

    def test_never_overrides_a_verdict_and_can_be_off(self):
        t = trace(Client(), "mistral", contract=C)
        t.client.ocr.process("doc-a")
        t.mark(1, True)
        t.client.ocr.process("doc-a")
        self.assertEqual((t.records()[0]["accepted"], t.records()[0]["acceptance"]), (True, "explicit"))
        off = trace(Client(), "mistral", infer=False)
        off.client.ocr.process("x")
        off.client.ocr.process("x")
        self.assertIsNone(off.records()[0]["accepted"])

    def test_correction_and_no_input_leak(self):
        t = trace(Client(), "mistral")
        t.client.ocr.process("secret-doc")
        t.corrected(t.last)
        self.assertEqual(t.last["acceptance"], "inferred")
        self.assertNotIn("secret", str(t.records()) + str(t.report()))
        for r in t.records():
            self.assertFalse(any(len(str(v)) == 64 for v in r.values()))  # no input hash in records
