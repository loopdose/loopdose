import unittest

from loopdose import ContractError, evaluation_name
from loopdose.scorer import contract_scorer

C = {"task": "Extract number and total from an invoice", "unit": "invoice",
     "acceptance": {"verifier": "field_match", "fields": [{"name": "number", "type": "id"}, {"name": "total", "type": "number"}]}}


class ScorerTest(unittest.TestCase):
    def test_braintrust_and_langfuse_shapes(self):
        s = contract_scorer(C)
        ok = s(input="ignored", output={"number": "a-17", "total": "10.00"}, expected={"number": "A-17", "total": 10})
        self.assertEqual((ok["name"], ok["score"], ok["value"]), (evaluation_name(C), 1, 1))
        bad = s(output={"number": "A-17"}, expected_output={"number": "A-17", "total": 10}, metadata={})
        self.assertEqual((bad["score"], bad["metadata"]["wrong_fields"]), (0, ["total"]))

    def test_refuses_non_dicts(self):
        with self.assertRaises(ContractError):
            contract_scorer(C)(output="text", expected={})


if __name__ == "__main__":
    unittest.main()
