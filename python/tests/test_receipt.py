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
