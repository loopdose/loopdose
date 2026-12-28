import unittest

from loopdose import build_receipt, contract_fingerprint, verify_run
from loopdose.verify import ContractError

C = {"task": "Extract the total from an invoice", "unit": "invoice",
     "acceptance": {"verifier": "field_match", "fields": [{"name": "total", "type": "number"}], "min_acceptance_rate": 0.6}}
ITEMS = [{"id": "secret-unit-a", "output": {"total": 10}, "reference": {"total": 10}},
         {"id": "secret-unit-b", "output": {"total": 9}, "reference": {"total": 10}},
         {"id": "secret-unit-c", "output": {"total": 7}, "reference": {"total": 7}}]
CAP = {"id": "tesseract-ocr", "version": "5.3.4"}


class ReceiptTest(unittest.TestCase):
    def test_known_and_unknown_costs(self):
        v = verify_run(C, ITEMS)
        r = build_receipt(C, v, CAP, costs={"provider": 0, "compute": 3000, "review": 0, "correction": 0, "other": 0, "setup": 0})
        self.assertEqual((r["accepted"], r["full_cost_micros"], r["cost_per_accepted_micros"], r["meets_minimum"]), (2, 3000, 1500, True))
        p = build_receipt(C, v, CAP, costs={"provider": 0})
        self.assertIsNone(p["cost_per_accepted_micros"])

    def test_minimized(self):
        s = str(build_receipt(C, verify_run(C, ITEMS), CAP))
        for secret in ("secret-unit", "'total'", "Extract the total"):
            self.assertNotIn(secret, s)

    def test_same_fingerprint_as_server(self):
        # Value printed by receipt.mjs for the same contract.
        self.assertTrue(contract_fingerprint(C).startswith("sha256:a4a5e706eae5d"))

    def test_refuses_bad_input(self):
        v = verify_run(C, ITEMS)
        with self.assertRaises(ContractError):
            build_receipt(C, v, CAP, costs={"tips": 1})
        with self.assertRaises(ContractError):
            build_receipt(C, {"attempted": 1, "accepted": 2}, CAP)


if __name__ == "__main__":
    unittest.main()


class UnknownFieldsAndCorrectionsTest(unittest.TestCase):
    """Same rules as the server (verify.mjs, receipt.mjs)."""
    U = {"task": "Extract the total from an invoice", "unit": "invoice",
         "acceptance": {"verifier": "field_match", "fields": [{"name": "total", "type": "number", "allow_unknown": True}]}}

    def test_null_reference_needs_an_empty_output(self):
        run = lambda out: verify_run(self.U, [{"output": out, "reference": {"total": None}}])["accepted"]
        self.assertEqual(run({}), 1)
        self.assertEqual(run({"total": None}), 1)
        self.assertEqual(run({"total": "  "}), 1)
        self.assertEqual(run({"total": "1.471,89"}), 0)
        self.assertEqual(verify_run(C, [{"output": {}, "reference": {"total": None}}])["accepted"], 0)
        self.assertEqual(verify_run(self.U, [{"output": {}, "reference": {}}])["accepted"], 0, "an absent reference is not a null one")

    def test_flag_absent_keeps_the_fingerprint(self):
        plain = {"task": "Extract the total from an invoice", "unit": "invoice", "acceptance": {"verifier": "field_match", "fields": [{"name": "total", "type": "number", "allow_unknown": False}]}}
        bare = {"task": "Extract the total from an invoice", "unit": "invoice", "acceptance": {"verifier": "field_match", "fields": [{"name": "total", "type": "number"}]}}
        self.assertEqual(contract_fingerprint(plain), contract_fingerprint(bare))
        with self.assertRaises(ContractError):
            verify_run({**bare, "recovery_owner": "nobody"}, ITEMS)

    def test_receipt_can_correct_an_earlier_one(self):
        v = verify_run(C, ITEMS)
        first = build_receipt(C, v, CAP)
        fix = build_receipt(C, v, CAP, corrects={"receipt_id": first["receipt_id"], "reason": "late_error"})
        self.assertEqual(fix["corrects"], {"receipt_id": first["receipt_id"], "reason": "late_error"})
        with self.assertRaises(ContractError):
            build_receipt(C, v, CAP, corrects={"receipt_id": "x", "reason": "late_error"})


# D20 (L198): the evaluation rule has its own fingerprint, the same as receipt.mjs.
E = {"task": "Extract invoice fields", "unit": "invoice",
     "acceptance": {"verifier": "field_match", "min_fields": 2, "min_acceptance_rate": 0.9,
                    "fields": [{"name": "total", "type": "number", "tolerance": 0.5}, {"name": "invoice_date", "type": "date"},
                               {"name": "vat_id", "type": "id", "allow_unknown": True}]},
     "volume": 100, "budget": {"max_per_accepted": 0.02, "currency": "EUR"}}


class EvaluationFingerprintTest(unittest.TestCase):
    def test_same_as_server(self):
        from loopdose import evaluation_fingerprint
        # Values printed by receipt.mjs for E.
        self.assertEqual(evaluation_fingerprint(E), "sha256:2087db45de7a44576505f2ac679ee832fb25dd158022929ee8ebf5f5ccfb3a2d")
        self.assertEqual(contract_fingerprint(E), "sha256:9cf833e7cc9a4d8caac4cfad4de246a029cb3bed48f2b939bd31e44cdb08a73d")

    def test_decision_fields_do_not_split_the_rule(self):
        from loopdose import evaluation_fingerprint
        e = evaluation_fingerprint(E)
        for other in ({**E, "task": "Read totals for accounts payable"}, {**E, "volume": 9}, {k: v for k, v in E.items() if k != "budget"},
                      {**E, "acceptance": {**E["acceptance"], "min_acceptance_rate": 0.5}}):
            self.assertEqual(evaluation_fingerprint(other), e)
        self.assertNotEqual(evaluation_fingerprint({**E, "unit": "page"}), e)
        self.assertNotEqual(evaluation_fingerprint({**E, "acceptance": {**E["acceptance"], "min_fields": 3}}), e)
        r = build_receipt(E, {"attempted": 3, "accepted": 2}, CAP)
        self.assertEqual(r["evaluation_fingerprint"], e)


class OwnRouteTest(unittest.TestCase):
    """L199: own routes (own.<name>) and their optional stages, same rules as receipt.mjs."""

    def test_route_is_checked_and_kept(self):
        from loopdose.receipt import is_own_route
        self.assertTrue(is_own_route("own.acme-invoices"))
        self.assertFalse(is_own_route("own."))
        self.assertFalse(is_own_route("tesseract-ocr"))
        stages = [{"role": "ocr", "provider": "aws", "version": "2026-11", "source": "declared"}, {"role": "review", "source": "observed"}]
        r = build_receipt(C, {"attempted": 3, "accepted": 2}, {"id": "own.acme-invoices", "version": "3"}, route={"stages": stages})
        self.assertEqual(r["route"], {"stages": stages})
        for bad in ({"stages": []}, {"stages": [{"role": "ocr"}]}, {"stages": [{"role": "magic", "source": "declared"}]},
                    {"stages": [{"role": "ocr", "source": "declared", "secret": "x"}]}, {"stages": [{"role": "ocr", "source": "declared", "provider": "AWS Inc"}]}):
            with self.assertRaises(ContractError):
                build_receipt(C, {"attempted": 3, "accepted": 2}, CAP, route=bad)

    def test_client_needs_route_consent(self):
        from loopdose import Client
        r = build_receipt(C, {"attempted": 3, "accepted": 2}, CAP, route={"stages": [{"role": "ocr", "source": "declared"}]})
        with self.assertRaises(ValueError):
            Client().submit_receipt(r, consent=True)


class ConditionsTest(unittest.TestCase):
    """L201: sample conditions and cost basis, same rules as receipt.mjs."""

    def test_conditions_are_checked_and_kept(self):
        c = {"document_quality": "degraded", "languages": ["es", "en"], "period_start": "2026-12-01",
             "period_end": "2026-12-27", "cost_basis": "invoice"}
        r = build_receipt(C, {"attempted": 3, "accepted": 2}, CAP, conditions=c)
        self.assertEqual(r["conditions"], {**c, "languages": ["en", "es"]})
        for bad in ({}, {"document_quality": "great"}, {"languages": ["ES"]}, {"languages": []}, {"cost_basis": "free"},
                    {"period_start": "2026-13-01"}, {"period_start": "2026-12-10", "period_end": "2026-12-01"}, {"secret": 1}):
            with self.assertRaises(ContractError):
                build_receipt(C, {"attempted": 3, "accepted": 2}, CAP, conditions=bad)
