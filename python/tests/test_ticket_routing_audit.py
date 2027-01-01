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
