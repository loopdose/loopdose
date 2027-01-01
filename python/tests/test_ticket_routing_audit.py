"""Run the public audit entry point from outside the checkout with no installed SDK."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "ticket-classification"


class TicketRoutingAuditTests(unittest.TestCase):
    def test_isolated_default_and_reviewed_batch(self):
        with tempfile.TemporaryDirectory() as work:
            command = [sys.executable, "-I", "-S", str(EXAMPLE / "compare.py")]
            original = json.loads(subprocess.check_output(command, cwd=work))
            self.assertEqual(original["router-a"]["cost_per_accepted_micros"], 8000)
            self.assertTrue(original["router-a"]["meets_minimum"])
            batch = json.loads((EXAMPLE / "sample.json").read_text(encoding="utf-8"))
            batch["contract"]["acceptance"]["min_acceptance_rate"] = 0.9
            path = Path(work) / "next week.json"
            path.write_text(json.dumps(batch), encoding="utf-8")
            updated = json.loads(subprocess.check_output([*command, str(path)], cwd=work))
            self.assertFalse(updated["router-a"]["meets_minimum"])
            self.assertTrue(updated["router-b"]["meets_minimum"])
            self.assertEqual(updated["router-b"]["cost_per_accepted_micros"], 10000)

    def test_rejects_bad_ticket_ids_before_scoring(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "export.json"
            command = [sys.executable, "-I", "-S", str(EXAMPLE / "compare.py"), str(path)]
            batch = json.loads((EXAMPLE / "sample.json").read_text(encoding="utf-8"))
            # A second row for the failed assignment would change A's accuracy to 3/5.
            batch["tickets"][2]["id"] = "case-private"
            for extra in ({"id": "case-private"}, {"id": " case-private\t"},
                          {"id": ""}, {"id": "  "}, {"id": None}, {"id": 3}, {}):
                with self.subTest(extra=extra):
                    row = dict(batch["tickets"][2])
                    del row["id"]
                    row.update(extra)
                    path.write_text(json.dumps({**batch, "tickets": batch["tickets"] + [row]}),
                                    encoding="utf-8")
                    result = subprocess.run(command, cwd=work, text=True, capture_output=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("distinct nonempty string ID", result.stderr)
                    self.assertNotIn("case-private", result.stderr)

    def test_manual_example_and_notebook_match_the_evaluator(self):
        caller = (EXAMPLE / "audit.yml").read_text(encoding="utf-8")
        self.assertIn("default: public-example", caller)
        self.assertIn("batch: ${{ inputs.batch }}", caller)
        self.assertIn("ticket-routing-audit.yml@e69056fb7076f9d3bd752b315859169bbd1e2d73", caller)
        notebook = json.loads((EXAMPLE / "audit.ipynb").read_text(encoding="utf-8"))
        preview, export = ["".join(c["source"]) for c in notebook["cells"]
                           if c["cell_type"] == "code"]
        original = json.loads((EXAMPLE / "sample.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as work:
            for floor, winner in [(75, "A"), (76, "B"), (90, "B"), (100, "B")]:
                with self.subTest(floor=floor):
                    code = preview.replace("minimum_percent = 75", f"minimum_percent = {floor}")
                    output = subprocess.check_output(
                        [sys.executable, "-I", "-S", "-c", code + "\n" + export],
                        cwd=work, text=True)
                    message, data = output.split("{", 1)
                    self.assertIn(f"At {floor}% choose {winner}", message)
                    path = Path(work) / "example.json"
                    path.write_text("{" + data, encoding="utf-8")
                    original["contract"]["acceptance"]["min_acceptance_rate"] = floor / 100
                    self.assertEqual(json.loads("{" + data), original)
                    result = json.loads(subprocess.check_output(
                        [sys.executable, "-I", "-S", str(EXAMPLE / "compare.py"), str(path)],
                        cwd=work))
                    eligible = {k: v["cost_per_accepted_micros"] for k, v in result.items()
                                if v["meets_minimum"]}
                    self.assertEqual(min(eligible, key=eligible.get), "router-" + winner.lower())

    def test_pull_request_replaces_the_batch_at_a_fixed_floor(self):
        caller = (EXAMPLE / "review-routing.yml").read_text(encoding="utf-8")
        self.assertIn("uses: loopdose/loopdose/.github/workflows/ticket-routing-audit.yml@e69056fb7076f9d3bd752b315859169bbd1e2d73", caller)
        self.assertIn("batch: audits/current.json", caller)
        batch = json.loads((EXAMPLE / "sample.json").read_text(encoding="utf-8"))
        batch["contract"]["acceptance"]["min_acceptance_rate"] = 0.90
        ticket = next(row for row in batch["tickets"] if row["id"] == "T3")
        self.assertIsNone(ticket["router-a"])
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "audits" / "current.json"
            path.parent.mkdir()
            for prediction, correct, winner, cost in [
                    (None, 3, "router-b", 10000), ("access", 4, "router-a", 6000)]:
                with self.subTest(prediction=prediction):
                    ticket["router-a"] = prediction
                    path.write_text(json.dumps(batch), encoding="utf-8")
                    results = json.loads(subprocess.check_output(
                        [sys.executable, "-I", "-S", str(EXAMPLE / "compare.py"), str(path)],
                        cwd=work))
                    self.assertEqual(results["router-a"]["accepted"], correct)
                    self.assertEqual(results["router-a"]["meets_minimum"], correct == 4)
                    eligible = {k: v["cost_per_accepted_micros"] for k, v in results.items()
                                if v["meets_minimum"]}
                    self.assertEqual(min(eligible, key=eligible.get), winner)
                    self.assertEqual(eligible[winner], cost)
