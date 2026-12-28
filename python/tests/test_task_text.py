"""Task text stays intact through validation and transport, including Unicode."""
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, MagicMock

from loopdose import Client, validate_contract, contract_fingerprint, evaluation_fingerprint

VECTORS = json.loads((Path(__file__).parents[2] / "task-text-vectors.json").read_text())
BASE = VECTORS["legacy"]["contract"]


class TaskTextTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        opener = Mock()
        def request(req, timeout):
            self.assertLess(len(req.data), 16000, 'UTF-8 task must fit the MCP body limit')
            data = json.loads(req.data)
            self.calls.append(data)
            r = MagicMock()
            r.headers = {"Content-Type": "application/json"}
            r.read.return_value = json.dumps({"jsonrpc": "2.0", "id": data["id"],
                "result": {"content": [{"type": "text", "text": "{}"}]}}).encode()
            r.__enter__.return_value = r
            return r
        opener.open.side_effect = request
        self.client = Client(opener=opener)

    def test_recorded_queries_and_unicode_boundary_are_sent_whole(self):
        for task in [x["arguments"]["task"] for x in VECTORS["real_queries"]] + ["x" * 2000, "😀" * 2000]:
            with self.subTest(length=len(task)):
                self.assertEqual(validate_contract({**BASE, "task": task})["task"], task)
                self.client.choose_tool(task)
                self.client.check_contract({}, task=task)
                self.client.compare_outcomes(task=task)
                self.client.search(query=task)
                for call in self.calls[-4:]:
                    args = call["params"]["arguments"]
                    self.assertEqual(args.get("task", args.get("query")), task)

    def test_over_limit_rejected_before_transport(self):
        for task in ["x" * 2001, "😀" * 2001]:
            with self.subTest(length=len(task)):
                for action in [lambda: validate_contract({**BASE, "task": task}),
                               lambda: self.client.choose_tool(task),
                               lambda: self.client.check_contract({}, task=task),
                               lambda: self.client.compare_outcomes(task=task),
                               lambda: self.client.search(query=task)]:
                    with self.assertRaisesRegex(ValueError, "2000.*2001"):
                        action()
        self.assertEqual(self.calls, [])

    def test_short_contract_fingerprints_are_unchanged(self):
        self.assertEqual(contract_fingerprint(BASE), VECTORS["legacy"]["contract_fingerprint"])
        self.assertEqual(evaluation_fingerprint(BASE), VECTORS["legacy"]["evaluation_fingerprint"])
