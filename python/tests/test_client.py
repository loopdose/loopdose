import json
import unittest
from unittest.mock import Mock, MagicMock
from loopdose import Client, LoopdoseError

class ClientTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.opener = Mock()
        def open_request(req, timeout):
            request = json.loads(req.data)
            self.calls.append(req)
            r = MagicMock()
            r.headers = {"Content-Type": "application/json"}
            result = {"content": [{"type": "text", "text": '{"results":[{"id":"local-only"}]}'}]}
            if request["method"] != "tools/call":
                result = {"method": request["method"]}
            r.read.return_value = json.dumps({"jsonrpc":"2.0", "id":request["id"], "result": result}).encode()
            r.__enter__.return_value = r
            return r
        self.opener.open.side_effect = open_request
        self.client = Client(opener=self.opener)

    def test_search_compare(self):
        self.assertEqual(self.client.search(category="documents")["results"][0]["id"], "local-only")
        self.client.compare(["a", "b"])
        self.assertEqual(json.loads(self.calls[0].data)["params"]["arguments"]["category"], "documents")
        self.assertNotIn("X-loopdose-analytics-id", self.calls[0].headers)
        self.assertNotIn("Authorization", self.calls[0].headers)
        self.assertEqual(json.loads(self.calls[1].data)["params"]["name"], "compare_capabilities")

    def test_input(self):
        with self.assertRaises(ValueError): self.client.compare(["a", "a"])
        with self.assertRaises(ValueError): self.client.search(limit=0)
        with self.assertRaises(ValueError): Client(endpoint="http://example.org/mcp")
        with self.assertRaises(ValueError): self.client.compare([[1], [2]])

    def test_protocol(self):
        self.assertEqual(self.client.initialize()["method"], "initialize")
        self.assertEqual(self.client.list_tools()["method"], "tools/list")


class ReceiptSubmitTests(unittest.TestCase):
    def test_submit_receipt(self):
        sent = []
        opener = Mock()
        def open_request(req, timeout):
            sent.append(req)
            r = MagicMock(); r.status = 202
            r.read.return_value = b'{"id":"x","status":"pending","public":false}'
            r.__enter__.return_value = r
            return r
        opener.open.side_effect = open_request
        c = Client(opener=opener, identity_token="a" * 43)
        with self.assertRaises(ValueError):
            c.submit_receipt({"a": 1})
        self.assertEqual(c.submit_receipt({"schema_version": "0.1"}, consent=True)["status"], "pending")
        self.assertEqual(sent[0].full_url, "https://loopdose.com/api/evidence")
        self.assertEqual(json.loads(sent[0].data), {"consent": True, "receipt": {"schema_version": "0.1"}})
        with self.assertRaises(ValueError):
            Client(opener=opener).submit_receipt({}, consent=True)


class VerifierParityTests(unittest.TestCase):
    def test_shared_vectors(self):
        import pathlib
        from loopdose import norm_number, norm_date, norm_id, norm_text, verify_run
        v = json.loads((pathlib.Path(__file__).parents[2] / "verify-vectors.json").read_text())
        for fn, key in ((norm_number, "number"), (norm_date, "date"), (norm_id, "id"), (norm_text, "text")):
            for x, y in v[key]:
                self.assertEqual(fn(x), y, (key, x))
        self.assertEqual(verify_run(v["run"]["contract"], v["run"]["items"]), v["run"]["expected"])

    def test_contract_errors(self):
        from loopdose import validate_contract, ContractError, cost_per_accepted
        with self.assertRaises(ContractError):
            validate_contract({"task": "x"})
        self.assertIsNone(cost_per_accepted(5, 0))
        self.assertEqual(cost_per_accepted(11, 990), 11 / 990)


class QuoteTokenTests(unittest.TestCase):
    def test_token_only_on_write_tools(self):
        calls = []
        opener = Mock()
        def open_request(req, timeout):
            calls.append(req)
            r = MagicMock()
            r.headers = {"Content-Type": "application/json"}
            rid = json.loads(req.data)["id"]
            r.read.return_value = json.dumps({"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": "{}"}]}}).encode()
            r.__enter__.return_value = r
            return r
        opener.open.side_effect = open_request
        c = Client(opener=opener, identity_token="b" * 43)
        c.get_quotes("r1")
        c.request_quote({"task": "Extract invoice totals", "unit": "invoice",
                         "acceptance": {"verifier": "field_match", "fields": [{"name": "total", "type": "number"}]}})
        self.assertNotIn("Authorization", calls[0].headers)
        self.assertEqual(calls[1].headers["Authorization"], "Bearer " + "b" * 43)
        with self.assertRaises(ValueError):
            Client(opener=opener).request_quote({})
        with self.assertRaises(ValueError):
            Client(identity_token="short")


class ContractParityTest(unittest.TestCase):
    """The server returns contracts with a 0 budget or in any ECB currency; the SDK must accept them."""

    def test_server_contracts_validate(self):
        from loopdose import validate_contract, ContractError
        base = {"task": "Extract invoice totals", "unit": "invoice",
                "acceptance": {"verifier": "field_match", "fields": [{"name": "total", "type": "number"}]}}
        for budget in ({"max_per_accepted": 0, "currency": "USD"}, {"max_per_accepted": 0.006, "currency": "GBP"}):
            self.assertEqual(validate_contract({**base, "budget": budget})["budget"], budget)
        for bad in ({"max_per_accepted": -1, "currency": "USD"}, {"max_per_accepted": 1, "currency": "XXX"}):
            with self.assertRaises(ContractError):
                validate_contract({**base, "budget": bad})
