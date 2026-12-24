import io
import json
import unittest

from loopdose import Runner, measure_sample
from loopdose.providers import azure_invoice, mistral_ocr, textract_expense, _sigv4
from loopdose.verify import ContractError

CONTRACT = {"task": "Extract invoice number, date and total", "unit": "invoice",
            "acceptance": {"verifier": "field_match", "min_acceptance_rate": 0.8,
                           "fields": [{"name": "invoice_number", "type": "id"}, {"name": "date", "type": "date"},
                                      {"name": "total", "type": "number"}]}}
SAMPLES = [{"id": str(i), "document": b"%PDF-1.4 doc " + str(i).encode(),
            "reference": {"invoice_number": "INV-%d" % i, "date": "2026-01-%02d" % (i + 1), "total": 10 + i}} for i in range(10)]


def truth(doc):
    i = int(doc.split(b" ")[-1])
    return {"invoice_number": "INV-%d" % i, "date": "2026-01-%02d" % (i + 1), "total": 10 + i}


class Resp(io.BytesIO):
    def __init__(self, body, status=200, headers=None):
        super().__init__(json.dumps(body).encode())
        self.status, self.headers = status, headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class MeasureTest(unittest.TestCase):
    def test_compares_runners_on_the_same_rule_with_full_cost(self):
        good = Runner("good", truth, cost_per_call=0.01)
        cheap_bad = Runner("cheap", lambda d: {**truth(d), "total": 0} if int(d.split(b" ")[-1]) % 2 else truth(d), cost_per_call=0.001)
        broken = Runner("broken", lambda d: (_ for _ in ()).throw(RuntimeError("HTTP 500")), cost_per_call=0.005)
        r = measure_sample(CONTRACT, SAMPLES, [good, cheap_bad, broken], extra_costs={"review": 0.002})
        by = {x["runner"]: x for x in r["results"]}
        self.assertEqual(by["good"]["accepted"], 10)
        self.assertEqual(by["cheap"]["accepted"], 5)
        self.assertEqual(by["broken"]["accepted"], 0)
        self.assertEqual(len(by["broken"]["errors"]), 10)
        self.assertAlmostEqual(by["good"]["cost"]["per_accepted"], (0.01 + 0.002) * 10 / 10)
        self.assertEqual(r["best"], "good")  # cheap fails the 80% minimum
        self.assertEqual(by["cheap"]["fields"]["total"], 0.5)

    def test_limits(self):
        with self.assertRaises(ContractError):
            measure_sample(CONTRACT, SAMPLES * 6, [Runner("a", truth)])
        with self.assertRaises(ContractError):
            measure_sample(CONTRACT, SAMPLES, [Runner("a", truth)] * 5)

    def test_receipt_only_counts(self):
        r = measure_sample(CONTRACT, SAMPLES, [Runner("m", truth, 0.01, capability_id="mistral-ocr", version="mistral-ocr-latest")])
        rec = r["results"][0]["receipt"]
        self.assertEqual(rec["accepted"], 10)
        self.assertNotIn("INV-1", json.dumps(rec))


class ProviderShapes(unittest.TestCase):
    def test_mistral(self):
        sent = {}

        def opener(req, timeout):
            sent["body"] = json.loads(req.data)
            return Resp({"document_annotation": json.dumps({"invoice_number": "INV-3", "date": "2026-01-04", "total": "13"})})
        out = mistral_ocr("k", 0.002, opener=opener).run(b"%PDF-1.4 x")
        self.assertEqual(out, {"invoice_number": "INV-3", "date": "2026-01-04", "total": "13"})
        self.assertTrue(sent["body"]["document"]["document_url"].startswith("data:application/pdf;base64,"))

    def test_azure(self):
        calls = []

        def opener(req, timeout):
            calls.append(req.full_url)
            if len(calls) == 1:
                return Resp({}, 202, {"Operation-Location": "https://x/analyzeResults/1"})
            return Resp({"status": "succeeded", "analyzeResult": {"documents": [{"fields": {
                "InvoiceId": {"valueString": "INV-3"}, "InvoiceDate": {"valueDate": "2026-01-04"},
                "InvoiceTotal": {"valueCurrency": {"amount": 13.0}}}}]}})
        out = azure_invoice("https://x", "k", 0.01, opener=opener, poll_seconds=0).run(b"%PDF")
        self.assertEqual(out, {"invoice_number": "INV-3", "date": "2026-01-04", "total": 13.0})
        self.assertIn("prebuilt-invoice:analyze", calls[0])

    def test_textract(self):
        def opener(req, timeout):
            self.assertTrue(req.headers["Authorization"].startswith("AWS4-HMAC-SHA256 Credential=AK/"))
            return Resp({"ExpenseDocuments": [{"SummaryFields": [
                {"Type": {"Text": "INVOICE_RECEIPT_ID"}, "ValueDetection": {"Text": "INV-3"}},
                {"Type": {"Text": "INVOICE_RECEIPT_DATE"}, "ValueDetection": {"Text": "04/01/2026"}},
                {"Type": {"Text": "TOTAL"}, "ValueDetection": {"Text": "13.00"}}]}]})
        out = textract_expense("AK", "SK", "eu-west-1", 0.01, opener=opener).run(b"%PDF")
        self.assertEqual(out["invoice_number"], "INV-3")
        self.assertEqual(out["total"], "13.00")

    def test_sigv4_is_deterministic(self):
        from datetime import datetime, timezone
        t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        a = _sigv4("POST", "h", "r", "s", "T", b"{}", "AK", "SK", now=t)
        b = _sigv4("POST", "h", "r", "s", "T", b"{}", "AK", "SK", now=t)
        self.assertEqual(a["authorization"], b["authorization"])
        self.assertIn("SignedHeaders=content-type;host;x-amz-date;x-amz-target", a["authorization"])


if __name__ == "__main__":
    unittest.main()
