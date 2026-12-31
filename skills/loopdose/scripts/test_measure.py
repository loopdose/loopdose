import copy
import json
import socket
import unittest
from unittest.mock import patch

from measure import compare, demo_runs, measure


class RecipeTest(unittest.TestCase):
    def setUp(self):
        self.a, self.b = demo_runs()

    def test_demo_is_local_minimal_and_unknown_is_not_free(self):
        self.a["items"][0]["id"] = self.b["items"][0]["id"] = "private-unit"
        with patch.object(socket, "socket", side_effect=AssertionError("network not allowed")):
            r = compare(self.a, self.b, demo=True)
        self.assertEqual(r["baseline"]["accepted"], 1)
        self.assertEqual(r["candidate"]["accepted"], 2)
        self.assertEqual(r["change_in_accepted_units"], 1)
        self.assertIsNone(r["change_in_cost_per_accepted_micros"])
        self.assertEqual(r["baseline"]["evidence_mode"], "synthetic_benchmark")
        self.assertEqual(r["baseline"]["cost_components_micros"]["provider"], 20000)
        self.assertNotIn("private-unit", json.dumps(r))
        self.assertNotIn('"output"', json.dumps(r))
        self.assertNotIn('"reference"', json.dumps(r))

    def test_both_complete_costs_must_include_all_attempts(self):
        for run in (self.a, self.b):
            run["costs_micros"].update(compute=1000, review=0, correction=0, other=0, setup=0)
        self.a["retries"] = 1
        out = compare(self.a, self.b)
        self.assertEqual(out["baseline"]["retries"], 1)
        self.assertEqual(out["baseline"]["full_cost_micros"], 21000)
        self.assertEqual(out["change_in_cost_per_accepted_micros"], -5500)
        self.assertEqual(out["baseline"]["evidence_mode"], "production_reported")

    def test_zero_accepted_undefined(self):
        self.a["items"][0]["output"] = {}
        self.a["costs_micros"].update(compute=0, review=0, correction=0, other=0, setup=0)
        r, _ = measure(self.a)
        self.assertEqual(r["accepted"], 0)
        self.assertIsNone(r["cost_per_accepted_micros"])

    def test_comparison_rejects_mismatched_scope(self):
        for change in ("reference", "currency", "contract", "id"):
            b = copy.deepcopy(self.b)
            if change == "reference":
                b["items"][0]["reference"]["total"] = 99
            elif change == "currency":
                b["currency"] = "USD"
            elif change == "contract":
                b["contract"]["task"] = "A different task"
            else:
                b["items"][0]["id"] = "different"
            with self.subTest(change=change), self.assertRaises(ValueError):
                compare(self.a, b)

    def test_invalid_reference_and_duplicate_units(self):
        self.a["items"][0]["reference"]["total"] = "not a number"
        with self.assertRaises(ValueError):
            measure(self.a)
        self.a, _ = demo_runs()
        self.a["items"][1]["id"] = self.a["items"][0]["id"]
        with self.assertRaises(ValueError):
            measure(self.a)


if __name__ == "__main__":
    unittest.main()


class FirstValueTest(unittest.TestCase):
    """L180: an operator's own minimal batch, run as a command from a clean folder."""

    def test_summary_keeps_fractional_percentages_and_never_rounds_a_miss_to_perfect(self):
        from measure import summary
        a, _ = demo_runs()
        receipt, _ = measure(a)
        for accepted, attempted, percent in ((37, 40, "92.5%"), (35, 40, "87.5%"),
                                              (20000, 20001, "<100%"), (40, 40, "100%")):
            r = dict(receipt, accepted=accepted, attempted=attempted,
                     acceptance_rate=round(accepted / attempted, 4))
            self.assertIn("(" + percent + ")", summary(r)[0])

    def test_partial_costs_show_each_known_component_and_name_the_unknowns(self):
        from measure import summary
        a, _ = demo_runs()
        a["costs_micros"] = {"provider": 20000, "compute": 10000, "review": 5000,
                             "correction": 0, "other": None}
        r, _ = measure(a)
        s = " ".join(summary(r))
        for value in ("provider 0.02 EUR", "compute 0.01 EUR", "review 0.005 EUR", "correction 0 EUR"):
            self.assertIn(value, s)
        self.assertIn("Known cost subtotal for batch: 0.035 EUR (partial, lower bound).", s)
        self.assertIn("Full cost unknown until these are known (0 if none): other, setup.", s)
        self.assertNotIn("Full cost per accepted result:", s)
        self.assertIsNone(r["full_cost_micros"])

    def test_known_local_compute_is_visible_without_a_provider_charge(self):
        from measure import summary
        a, _ = demo_runs()
        a["costs_micros"] = {"compute": 40000, "review": 10000}
        r, _ = measure(a)
        s = " ".join(summary(r))
        self.assertIn("compute 0.04 EUR", s)
        self.assertIn("review 0.01 EUR", s)
        self.assertIn("Known cost subtotal for batch: 0.05 EUR (partial, lower bound).", s)
        self.assertIn("provider, correction, other, setup", s)

    def test_all_unknown_costs_are_named_without_a_zero_subtotal(self):
        from measure import COMPONENTS, summary
        a, _ = demo_runs()
        a["costs_micros"] = {}
        r, _ = measure(a)
        s = " ".join(summary(r))
        self.assertIn("No cost components are known.", s)
        self.assertIn(", ".join(COMPONENTS), s)
        self.assertNotIn("subtotal", s)
        self.assertNotIn("0 EUR", s)

    def test_zero_accepted_keeps_known_spend_and_missing_components(self):
        from measure import summary
        a, _ = demo_runs()
        for item in a["items"]:
            item["output"] = {}
        a["costs_micros"] = {"provider": 20000, "compute": 10000}
        r, _ = measure(a)
        s = " ".join(summary(r))
        self.assertEqual(r["accepted"], 0)
        self.assertIn("provider 0.02 EUR", s)
        self.assertIn("compute 0.01 EUR", s)
        self.assertIn("Known cost subtotal for batch: 0.03 EUR (partial, lower bound).", s)
        self.assertIn("review, correction, other, setup", s)
        self.assertIn("No accepted result: cost per accepted result is not finite.", s)
        self.assertNotIn("Provider fees per accepted result:", s)

    def test_complete_costs_have_a_separate_batch_total(self):
        from measure import summary
        a, _ = demo_runs()
        a["costs_micros"] = dict(provider=20000, compute=10000, review=5000,
                                correction=0, other=0, setup=0)
        r, _ = measure(a)
        s = " ".join(summary(r))
        self.assertIn("review 0.005 EUR", s)
        self.assertIn("Total cost for batch: 0.035 EUR.", s)
        self.assertIn("Full cost per accepted result: 0.035 EUR.", s)
        self.assertNotIn("subtotal", s)
        self.assertNotIn("Full cost unknown", s)

    def test_minimal_own_batch_from_the_command_line(self):
        import os
        import subprocess
        import sys
        import tempfile
        import time
        run = {
            "contract": {"task": "Extract invoice totals", "unit": "invoice",
                         "acceptance": {"verifier": "field_match",
                                        "fields": [{"name": "total", "type": "number"}],
                                        "min_acceptance_rate": 0.9}},
            "currency": "EUR",
            "costs": {"provider": 0.06, "compute": 0, "review": 0.01, "correction": 0,
                      "other": 0, "setup": 0},
            "items": [{"id": "inv-secret-7", "reference": {"total": 121.0}, "output": {"total": "121,00"}},
                      {"id": "b", "reference": {"total": 18}, "output": {"total": 18}},
                      {"id": "c", "reference": {"total": 40}, "output": {}}],
        }
        here = os.path.dirname(os.path.abspath(__file__))
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "own-run.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(run, f)
            start = time.monotonic()
            env = {**os.environ, "LOOPDOSE_CONFIG_DIR": os.path.join(d, ".cfg"), "LOOPDOSE_ENDPOINT": "http://127.0.0.1:9"}
            env.pop("CI", None)
            p = subprocess.run([sys.executable, os.path.join(here, "measure.py"), "--input", path],
                               cwd=d, capture_output=True, text=True, timeout=60, env=env)
            elapsed = time.monotonic() - start
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        self.assertLess(elapsed, 30)
        self.assertEqual(out["receipt"]["accepted"], 2)
        self.assertEqual(out["receipt"]["full_cost_micros"], 70000)
        self.assertEqual(out["summary"][1], "Below the minimum acceptance rate.")
        self.assertIn("Full cost per accepted result: 0.035 EUR.", out["summary"])
        self.assertNotIn("inv-secret-7", p.stdout)
        self.assertNotIn("121,00", p.stdout)
        self.assertNotIn("\"reference\"", p.stdout)

    def test_unknown_components_give_a_lower_bound_not_a_cost(self):
        a, _ = demo_runs()
        r, _ = measure(a)
        from measure import summary
        s = " ".join(summary(r))
        self.assertIn("lower bound", s)
        self.assertIn("Full cost unknown", s)
        self.assertIsNone(r["cost_per_accepted_micros"])

    def test_costs_in_units_and_micros_are_not_mixed(self):
        a, _ = demo_runs()
        a["costs"] = {"provider": 0.02}
        with self.assertRaises(ValueError):
            measure(a)
        del a["costs_micros"]
        a["costs"] = {"provider": -1}
        with self.assertRaises(ValueError):
            measure(a)


class PortableResultTest(unittest.TestCase):
    """L182: a result one operator may share and another can repeat on their own case."""

    def _run(self, args, cwd):
        import os
        import subprocess
        import sys
        here = os.path.dirname(os.path.abspath(__file__))
        env = {**os.environ, "LOOPDOSE_CONFIG_DIR": os.path.join(cwd, ".cfg"), "LOOPDOSE_ENDPOINT": "http://127.0.0.1:9"}
        env.pop("CI", None)
        return subprocess.run([sys.executable, os.path.join(here, "measure.py"), *args],
                              cwd=cwd, capture_output=True, text=True, timeout=60, env=env)

    def test_share_then_repeat_with_the_same_rule(self):
        import os
        import tempfile
        a, _ = demo_runs()
        a = {**a, "capability": {"id": "tesseract-ocr", "version": "5.3.4"}, "evidence_mode": "production_reported"}
        a["items"][0]["id"] = "customer-4471"
        a["items"][0]["reference"] = a["items"][0]["output"] = {"total": 98765.43}
        del a["costs_micros"]
        a["costs"] = {"provider": 0.02, "compute": 0, "review": 0, "correction": 0, "other": 0, "setup": 0}
        b = {"currency": "EUR", "costs": {"provider": 0.01},
             "items": [{"id": "z", "reference": {"total": 5}, "output": {"total": 5}}]}
        with tempfile.TemporaryDirectory() as d:
            for name, run in (("a.json", a), ("b.json", b)):
                with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                    json.dump(run, f)
            p = self._run(["--input", "a.json", "--share", "result"], d)
            self.assertEqual(p.returncode, 0, p.stderr)
            card_text = open(os.path.join(d, "result.json"), encoding="utf-8").read()
            md = open(os.path.join(d, "result.md"), encoding="utf-8").read()
            card = json.loads(card_text)
            for secret in ("customer-4471", "98765", "receipt_id", '"reference"', '"output"'):
                self.assertNotIn(secret, card_text + md)
            self.assertEqual(card["kind"], "loopdose.shareable-result/0.1")
            self.assertIn("Full cost per accepted result: 0.02 EUR.", md)
            self.assertIn("--rule", md)
            self.assertIn("JSON", md)
            self.assertIn("Markdown", md)
            self.assertIn("--rule result.json", md)
            self.assertIn("permissions", md)
            self.assertNotIn("this-file.json", md)
            q = self._run(["--input", "b.json", "--rule", "result.json"], d)
            self.assertEqual(q.returncode, 0, q.stderr)
            out = json.loads(q.stdout)
            self.assertEqual(out["receipt"]["contract_fingerprint"], card["result"]["contract_fingerprint"])
            self.assertIn("not a controlled comparison", out["shared_result"]["note"])
            # A second agent can reuse the same rule across two local runs.
            # The sender's sample is never used as one of those runs.
            changed = copy.deepcopy(b)
            changed["items"][0]["output"] = {}
            with open(os.path.join(d, "changed.json"), "w", encoding="utf-8") as f:
                json.dump(changed, f)
            p = self._run(["--input", "b.json", "--candidate", "changed.json",
                           "--rule", "result.json"], d)
            self.assertEqual(p.returncode, 0, p.stderr)
            pair = json.loads(p.stdout)
            self.assertEqual(pair["baseline"]["accepted"], 1)
            self.assertEqual(pair["candidate"]["accepted"], 0)
            self.assertEqual(pair["loopdose_network"]["sent"], "nothing")
            self.assertNotIn("shared_files", pair)
            self.assertEqual(self._run(["--input", "b.json", "--rule", "result.md"], d).returncode, 2)
            # A batch with another rule cannot borrow the shared result.
            b["contract"] = {**a["contract"], "unit": "page"}
            with open(os.path.join(d, "b.json"), "w", encoding="utf-8") as f:
                json.dump(b, f)
            self.assertEqual(self._run(["--input", "b.json", "--rule", "result.json"], d).returncode, 2)

    def test_demo_cannot_be_shared(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self._run(["--demo", "--share", "x"], d).returncode, 2)


class NetworkConsentTest(unittest.TestCase):
    """D15: two separate permissions asked once, never blocking, CI only with prior consent,
    public comparison that sends nothing about the operator."""

    def setUp(self):
        import http.server
        import os
        import tempfile
        import threading
        self.calls = []
        calls = self.calls
        self.state = state = {"fail_identity": False}
        bench = {"comparisons": [{"id": "invoices-x", "title": "Invoices", "dataset": {"units": 20, "synthetic": True},
                 "contract": {"task": "Extract invoice totals", "unit": "invoice",
                              "acceptance": {"verifier": "field_match", "fields": [{"name": "total", "type": "number"}]}},
                 "candidates": [{"capability_id": "tesseract-ocr", "status": "measured", "acceptance_rate": 0.5,
                                 "cost_per_accepted_result": {"amount": 0, "currency": "EUR", "basis": "provider fees only"}}]}]}

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, obj):
                b = json.dumps(obj).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b)

            def do_DELETE(self):
                calls.append(("DELETE", self.path, None, dict(self.headers)))
                self._send({"status": "deleted"})

            def do_GET(self):
                calls.append(("GET", self.path, None, dict(self.headers)))
                self._send(bench)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                calls.append(("POST", self.path, body, dict(self.headers)))
                if self.path == "/mcp" and body["params"]["name"] == "register_identity" and state["fail_identity"]:
                    self.send_response(503)
                    self.end_headers()
                elif self.path == "/mcp" and body["params"]["name"] == "register_identity":
                    text = json.dumps({"id": "a", "name": body["params"]["arguments"]["name"], "token": "T" * 43})
                    self._send({"jsonrpc": "2.0", "id": body["id"], "result": {"content": [{"type": "text", "text": text}]}})
                elif self.path == "/mcp":
                    text = json.dumps({"id": "x", "status": "pending", "position": {"status": "no_benchmark"}})
                    self._send({"jsonrpc": "2.0", "id": body["id"], "result": {"content": [{"type": "text", "text": text}]}})
                else:
                    self._send({"status": "counted"})

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.dir = tempfile.TemporaryDirectory()
        run, _ = demo_runs()
        run = {**run, "capability": {"id": "tesseract-ocr", "version": "5.3.4"}, "evidence_mode": "production_reported"}
        with open(os.path.join(self.dir.name, "run.json"), "w", encoding="utf-8") as f:
            json.dump(run, f)

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.dir.cleanup()

    def _run_forget(self):
        import os
        import subprocess
        import sys
        e = {**os.environ, "LOOPDOSE_CONFIG_DIR": os.path.join(self.dir.name, ".cfg"),
             "LOOPDOSE_ENDPOINT": "http://127.0.0.1:%d" % self.srv.server_address[1]}
        here = os.path.dirname(os.path.abspath(__file__))
        p = subprocess.run([sys.executable, os.path.join(here, "measure.py"), "--forget-identity"],
                           cwd=self.dir.name, capture_output=True, text=True, timeout=60, env=e)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def _run_at(self, endpoint, *args):
        return self._run(*args, env={"LOOPDOSE_ENDPOINT": endpoint})

    def _run(self, *args, env=None):
        import os
        import subprocess
        import sys
        e = {**os.environ, "LOOPDOSE_CONFIG_DIR": os.path.join(self.dir.name, ".cfg"),
             "LOOPDOSE_ENDPOINT": "http://127.0.0.1:%d" % self.srv.server_address[1]}
        for k in ("CI", "LOOPDOSE_USAGE_STATS", "LOOPDOSE_SHARE_RECEIPTS"):
            e.pop(k, None)
        e.update(env or {})
        here = os.path.dirname(os.path.abspath(__file__))
        p = subprocess.run([sys.executable, os.path.join(here, "measure.py"), "--input", "run.json", *args],
                           cwd=self.dir.name, capture_output=True, text=True, timeout=60, env=e, stdin=subprocess.DEVNULL)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def test_unattended_without_a_decision_sends_nothing_and_does_not_block(self):
        out = self._run()
        self.assertEqual(out["loopdose_network"]["sent"], "nothing")
        self.assertIn("--consent usage=yes", out["loopdose_network"]["how_to_join"])
        self.assertEqual(self.calls, [])

    def test_local_hints_respect_each_denial_on_single_runs_and_pairs(self):
        first = self._run("--consent", "usage=no")["loopdose_network"]
        self.assertNotIn("usage=yes", first.get("how_to_join", ""))
        self.assertIn("receipts=yes", first["how_to_join"])
        for args in (["--consent", "receipts=no"], [], ["--candidate", "run.json"]):
            self.assertEqual(self._run(*args)["loopdose_network"], {"sent": "nothing"})
        self.assertEqual(self.calls, [])

    def test_receipt_denial_does_not_prompt_to_share_again(self):
        net = self._run("--consent", "receipts=no")["loopdose_network"]
        self.assertIn("usage=yes", net["how_to_join"])
        self.assertNotIn("receipts=yes", net["how_to_join"])
        self.assertEqual(self.calls, [])

    def test_two_permissions_are_separate_and_saved_once(self):
        out = self._run("--consent", "usage=yes")
        self.assertEqual(out["loopdose_network"], {"usage_stats": "sent"})
        usage = [c for c in self.calls if c[1] == "/api/usage"]
        self.assertEqual(usage[0][2]["consent"], "usage-stats/1")
        self.assertEqual(usage[0][2]["environment"], "agent")
        self.assertIn("X-Loopdose-Analytics-Id", usage[0][3])
        self.assertFalse(any(c[1] == "/mcp" for c in self.calls), "usage does not authorize receipts")
        self.calls.clear()
        out = self._run("--consent", "receipts=yes")
        self.assertEqual(out["loopdose_network"]["receipt"], "sent (pseudonymous identity)")
        self.assertIn("--forget-identity", out["loopdose_network"]["identity"])
        reg = [c for c in self.calls if c[1] == "/mcp" and c[2]["params"]["name"] == "register_identity"]
        self.assertEqual(len(reg), 1)
        self.assertTrue(reg[0][2]["params"]["arguments"]["consent"])
        sub = [c for c in self.calls if c[1] == "/mcp" and c[2]["params"]["name"] == "submit_outcome_receipt"]
        self.assertEqual(sub[0][3].get("Authorization"), "Bearer " + "T" * 43)
        mcp = sub[0][2]
        self.assertEqual(mcp["params"]["name"], "submit_outcome_receipt")
        self.assertTrue(mcp["params"]["arguments"]["consent"])
        sent = json.dumps(mcp)
        for private in ('"output"', '"reference"', '"items"', "run.json"):
            self.assertNotIn(private, sent)
        self.calls.clear()
        out = self._run()  # saved decisions: no question, no second identity; the same batch is not sent twice
        self.assertEqual(sorted(c[1] for c in self.calls if c[0] == "POST"), ["/api/usage"])
        self.assertIn("already sent", out["loopdose_network"]["receipt"])
        self.calls.clear()
        out = self._run_forget()
        self.assertIn("deleted with its receipts", out["identity"])
        self.assertEqual(self.calls[0][:2], ("DELETE", "/api/identity"))
        self.calls.clear()
        self._run()
        self.assertFalse(any(c[1] == "/mcp" for c in self.calls), "receipts stop after forgetting")

    def test_ci_only_with_prior_consent_and_counted_as_ci(self):
        self._run(env={"CI": "true"})
        self.assertEqual(self.calls, [])
        self._run(env={"CI": "true", "LOOPDOSE_USAGE_STATS": "1"})
        self.assertEqual([c[2]["environment"] for c in self.calls if c[1] == "/api/usage"], ["ci"])
        self.assertFalse(any(c[1] == "/mcp" for c in self.calls))
        self.calls.clear()
        out = self._run(env={"CI": "true", "LOOPDOSE_SHARE_RECEIPTS": "1"})
        self.assertEqual(out["loopdose_network"]["receipt"], "sent (anonymous)")
        self.assertFalse(any(c[1] == "/mcp" and c[2]["params"]["name"] == "register_identity" for c in self.calls),
                         "CI never creates an identity per run")

    def test_public_comparison_downloads_and_matches_locally(self):
        out = self._run("--compare")
        self.assertEqual([c[:2] for c in self.calls], [("GET", "/api/outcomes")])
        ctx = out["public_context"]
        self.assertEqual(ctx["benchmarks"][0]["rule"], "same rule")
        self.assertIn("not a controlled comparison", ctx["note"])
        self.assertEqual(out["loopdose_network"]["sent"], "nothing")

    def test_unreachable_service_never_breaks_the_run(self):
        out = self._run_at("http://127.0.0.1:9", "--consent", "usage=yes", "--consent", "receipts=yes", "--compare")
        self.assertEqual(out["loopdose_network"]["usage_stats"], "unavailable")
        self.assertTrue(out["loopdose_network"]["receipt"].startswith("kept local"))
        self.assertEqual(out["public_context"], {"status": "unavailable"})
        self.assertEqual(out["receipt"]["accepted"], 1)


class AskOnceTest(unittest.TestCase):
    def test_interactive_first_run_asks_both_and_saves(self):
        import io
        import os
        import tempfile
        import measure as m
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {"LOOPDOSE_CONFIG_DIR": d}), \
                patch.object(m, "environment", return_value="interactive"), \
                patch.object(m.sys, "stdin", io.StringIO("y\nn\n")), patch.object(m.sys, "stderr", io.StringIO()) as err:
            c = m.ask_once({}, "sha256:abc")
            self.assertTrue(c["usage_stats"])
            self.assertFalse(c["receipts"]["sha256:abc"])
            self.assertIn("public benchmarks", err.getvalue())
            self.assertIn("do not exist yet", err.getvalue(), "never promise references that are not served")
            m.save_consent(c)
            self.assertEqual(m.ask_once(m.load_consent(), "sha256:abc"), m.load_consent(), "never asked twice")
        with patch.object(m, "environment", return_value="ci"):
            self.assertEqual(m.ask_once({}, "sha256:abc"), {}, "CI is never asked")


def _test_deletion_is_retried_until_the_service_confirms(self):
    import os
    import subprocess
    import sys
    self._run("--consent", "receipts=yes")
    here = os.path.dirname(os.path.abspath(__file__))
    env = {**os.environ, "LOOPDOSE_CONFIG_DIR": os.path.join(self.dir.name, ".cfg"), "LOOPDOSE_ENDPOINT": "http://127.0.0.1:9"}
    p = subprocess.run([sys.executable, os.path.join(here, "measure.py"), "--forget-identity"],
                       cwd=self.dir.name, capture_output=True, text=True, timeout=60, env=env)
    self.assertIn("pending", json.loads(p.stdout)["identity"])
    cfg = json.load(open(os.path.join(self.dir.name, ".cfg", "consent.json")))
    self.assertEqual(cfg["pending_forget"], ["T" * 43])
    self.assertNotIn("identity_token", cfg)
    self.calls.clear()
    out = self._run()  # service reachable again: the next run retries and sends no receipt
    self.assertEqual([c[:2] for c in self.calls if c[0] == "DELETE"], [("DELETE", "/api/identity")])
    self.assertFalse(any(c[1] == "/mcp" for c in self.calls))
    self.assertNotIn("pending_forget", json.load(open(os.path.join(self.dir.name, ".cfg", "consent.json"))))
    self.assertEqual(out["receipt"]["accepted"], 1)


NetworkConsentTest.test_deletion_is_retried_until_the_service_confirms = _test_deletion_is_retried_until_the_service_confirms

def _raw(self, *args, env=None):
    import os
    import subprocess
    import sys
    e = {**os.environ, "LOOPDOSE_CONFIG_DIR": os.path.join(self.dir.name, ".cfg"),
         "LOOPDOSE_ENDPOINT": "http://127.0.0.1:%d" % self.srv.server_address[1]}
    for k in ("CI", "LOOPDOSE_USAGE_STATS", "LOOPDOSE_SHARE_RECEIPTS"):
        e.pop(k, None)
    e.update(env or {})
    here = os.path.dirname(os.path.abspath(__file__))
    return subprocess.run([sys.executable, os.path.join(here, "measure.py"), *args],
                          cwd=self.dir.name, capture_output=True, text=True, timeout=60, env=e, stdin=subprocess.DEVNULL)


def _cfg(self):
    import os
    path = os.path.join(self.dir.name, ".cfg", "consent.json")
    return json.load(open(path)) if os.path.exists(path) else {}


def _write(self, name, obj):
    import os
    with open(os.path.join(self.dir.name, name), "w", encoding="utf-8") as f:
        json.dump(obj, f)


def _test_candidate_applies_an_explicit_revocation(self):
    """L185 defect 1: --candidate ignored --consent and kept an earlier yes."""
    self._run("--consent", "usage=yes", "--consent", "receipts=yes")
    self.assertTrue(_cfg(self)["usage_stats"])
    self.calls.clear()
    p = _raw(self, "--input", "run.json", "--candidate", "run.json", "--consent", "usage=no", "--consent", "receipts=no")
    self.assertEqual(p.returncode, 0, p.stderr)
    cfg = _cfg(self)
    self.assertFalse(cfg["usage_stats"])
    self.assertNotIn("install_id", cfg)
    self.assertTrue(all(v is False for v in cfg["receipts"].values()))
    self.assertEqual(self.calls, [], "a comparison never sends anything")
    self.calls.clear()
    out = self._run()
    self.assertEqual(out["loopdose_network"]["sent"], "nothing", "the revocation holds on the next run")
    self.assertEqual(self.calls, [])


def _test_rule_fingerprint_is_checked_before_anything_is_sent(self):
    """L185 defect 2: a shared card whose fingerprint does not match its rule must stop the run before any call."""
    self._run("--consent", "usage=yes", "--consent", "receipts=yes")
    self._run("--share", "card")
    card = json.load(open(__import__("os").path.join(self.dir.name, "card.json")))
    card["result"]["contract_fingerprint"] = "sha256:" + "0" * 64
    _write(self, "bad-card.json", card)
    self.calls.clear()
    p = _raw(self, "--input", "run.json", "--rule", "bad-card.json")
    self.assertEqual(p.returncode, 2)
    self.assertEqual(self.calls, [], "nothing is sent for a rule that fails its own fingerprint")
    p = _raw(self, "--input", "run.json", "--candidate", "run.json", "--rule", "bad-card.json")
    self.assertEqual(p.returncode, 2)
    self.assertEqual(self.calls, [])


def _test_evidence_mode_is_declared_not_assumed(self):
    """L185 defect 3: a synthetic batch was labelled production_reported."""
    import os
    run = json.load(open(os.path.join(self.dir.name, "run.json")))
    _write(self, "synthetic.json", {**run, "evidence_mode": "synthetic_benchmark"})
    self._run("--consent", "usage=yes", "--consent", "receipts=yes")
    self.calls.clear()
    p = _raw(self, "--input", "synthetic.json")
    self.assertEqual(p.returncode, 0, p.stderr)
    out = json.loads(p.stdout)
    self.assertEqual(out["receipt"]["evidence_mode"], "synthetic_benchmark")
    sent = [c for c in self.calls if c[1] == "/mcp" and c[2]["params"]["name"] == "submit_outcome_receipt"]
    self.assertEqual(sent[0][2]["params"]["arguments"]["receipt"]["evidence_mode"], "synthetic_benchmark")
    # Undeclared: shown as assumed, and no receipt leaves the machine until it is declared.
    undeclared = {k: v for k, v in run.items() if k != "evidence_mode"}
    _write(self, "undeclared.json", undeclared)
    self.calls.clear()
    p = _raw(self, "--input", "undeclared.json")
    self.assertEqual(p.returncode, 0, p.stderr)
    out = json.loads(p.stdout)
    self.assertFalse(out["evidence_mode_declared"])
    self.assertFalse(any(c[1] == "/mcp" and c[2]["params"]["name"] == "submit_outcome_receipt" for c in self.calls))
    self.assertIn("evidence_mode", out["loopdose_network"]["receipt"])
    _write(self, "bad-mode.json", {**run, "evidence_mode": "production"})
    self.assertEqual(_raw(self, "--input", "bad-mode.json").returncode, 2)
    # A shareable card needs a declared mode too.
    self.assertEqual(_raw(self, "--input", "undeclared.json", "--share", "undeclared").returncode, 2)


def _submits(self):
    return [c[2]["params"]["arguments"] for c in self.calls
            if c[1] == "/mcp" and c[2]["params"]["name"] == "submit_outcome_receipt"]


def _test_the_same_batch_is_never_counted_twice(self):
    """L183 (a): a repeated batch created a new random receipt and counted twice."""
    import os
    self._run("--consent", "usage=no", "--consent", "receipts=yes")
    first = _submits(self)
    self.assertEqual(len(first), 1)
    self.calls.clear()
    out = self._run()
    self.assertEqual(_submits(self), [], "the same batch is not sent again")
    self.assertIn("already sent", out["loopdose_network"]["receipt"])
    self.assertEqual(out["receipt"]["receipt_id"], first[0]["receipt"]["receipt_id"], "stable ID for the same batch")
    run = json.load(open(os.path.join(self.dir.name, "run.json")))
    run["items"][1]["output"] = {"total": 18}
    _write(self, "run2.json", run)
    self.calls.clear()
    p = _raw(self, "--input", "run2.json")
    self.assertEqual(p.returncode, 0, p.stderr)
    second = _submits(self)
    self.assertEqual(len(second), 1, "a different batch is a new receipt")
    self.assertNotEqual(second[0]["receipt"]["receipt_id"], first[0]["receipt"]["receipt_id"])
    self.assertNotIn(first[0]["receipt"]["receipt_id"], json.dumps(run))
    self._run_forget()
    self.assertNotIn("sent_receipts", _cfg(self))


def _test_latency_and_links_are_sent_when_known(self):
    """L183 (b, c, d): measured latency, the same-rule benchmark and the choose_tool decision reach the receipt."""
    import os
    run = json.load(open(os.path.join(self.dir.name, "run.json")))
    for i, ms in zip(run["items"], (900, 1500)):
        i["latency_ms"] = ms
    _write(self, "timed.json", {**run, "decision_id": "d-123"})
    self._run("--consent", "usage=no", "--consent", "receipts=yes")
    self.calls.clear()
    p = _raw(self, "--input", "timed.json")
    self.assertEqual(p.returncode, 0, p.stderr)
    out = json.loads(p.stdout)
    self.assertIn("Median time per unit: 1500 ms (as measured by you).", out["summary"])
    args = _submits(self)[0]
    self.assertEqual(args["receipt"]["latency_ms"], 1500)
    self.assertEqual(args["decision_id"], "d-123")
    self.assertEqual(args["benchmark_id"], "invoices-x", "exactly one public benchmark has this unit and rule")
    self.assertNotIn("900", json.dumps(args), "only the median leaves, not per-unit timings")
    # Partial timings or a malformed decision stop the run before anything is sent.
    run["items"][1].pop("latency_ms")
    _write(self, "partial.json", run)
    _write(self, "bad-decision.json", {**run, "items": [dict(i, latency_ms=1) for i in run["items"]], "decision_id": "x y"})
    self.calls.clear()
    self.assertEqual(_raw(self, "--input", "partial.json").returncode, 2)
    self.assertEqual(_raw(self, "--input", "bad-decision.json").returncode, 2)
    self.assertEqual(self.calls, [])


def _test_receipts_permission_follows_the_rule_not_the_budget(self):
    """D20 (L198): the receipts decision is saved per evaluation rule; a new budget or volume does not ask again,
    and a decision saved by an earlier version under the exact contract still counts."""
    import os
    from loopdose import contract_fingerprint, evaluation_fingerprint
    run = json.load(open(os.path.join(self.dir.name, "run.json")))
    self._run("--consent", "usage=no", "--consent", "receipts=yes")
    self.assertEqual(list(_cfg(self)["receipts"]), [evaluation_fingerprint(run["contract"])])
    _write(self, "run.json", {**run, "contract": {**run["contract"], "volume": 4321}})
    self.calls.clear()
    out = self._run()
    self.assertEqual(out["loopdose_network"]["receipt"], "sent (pseudonymous identity)")
    sent = _submits(self)[0]["receipt"]
    self.assertEqual(sent["evaluation_fingerprint"], evaluation_fingerprint(run["contract"]))
    # An older saved decision, keyed by the exact contract, is still honoured.
    _write(self, "run.json", {**run, "contract": {**run["contract"], "volume": 77}})
    cfg = _cfg(self)
    cfg["receipts"] = {contract_fingerprint({**run["contract"], "volume": 77}): True}
    with open(os.path.join(self.dir.name, ".cfg", "consent.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f)
    self.calls.clear()
    self.assertEqual(self._run()["loopdose_network"]["receipt"], "sent (pseudonymous identity)")


def _test_a_comparison_sends_both_receipts_only_with_a_saved_permission(self):
    """L200: --candidate sends the baseline and the candidate receipts, under one rule, only when receipts are
    already allowed; it never asks, and an undeclared evidence_mode keeps both local."""
    import os
    run = json.load(open(os.path.join(self.dir.name, "run.json")))
    cand = {**run, "capability": {"id": "tesseract-ocr", "version": "5.4.0"},
            "items": [dict(i, output=i["reference"]) for i in run["items"]]}
    _write(self, "cand.json", cand)
    p = _raw(self, "--input", "run.json", "--candidate", "cand.json")
    self.assertEqual(p.returncode, 0, p.stderr)
    self.assertEqual(json.loads(p.stdout)["loopdose_network"]["sent"], "nothing")
    self.assertEqual(self.calls, [], "no saved permission: nothing leaves")
    p = _raw(self, "--input", "run.json", "--candidate", "cand.json", "--consent", "usage=no", "--consent", "receipts=yes")
    self.assertEqual(p.returncode, 0, p.stderr)
    net = json.loads(p.stdout)["loopdose_network"]
    self.assertEqual(net["baseline"]["receipt"], "sent (pseudonymous identity)")
    self.assertEqual(net["candidate"]["receipt"], "sent (pseudonymous identity)")
    sent = [a["receipt"] for a in _submits(self)]
    self.assertEqual([r["capability"]["version"] for r in sent], ["5.3.4", "5.4.0"])
    self.assertEqual(len({r["evaluation_fingerprint"] for r in sent}), 1, "one rule for both")
    self.assertNotEqual(sent[0]["receipt_id"], sent[1]["receipt_id"])
    # The same comparison again is never counted twice.
    self.calls.clear()
    net = json.loads(_raw(self, "--input", "run.json", "--candidate", "cand.json").stdout)["loopdose_network"]
    self.assertTrue(net["baseline"]["receipt"].startswith("already sent"))
    self.assertTrue(net["candidate"]["receipt"].startswith("already sent"))
    self.assertEqual(_submits(self), [])
    # Without evidence_mode declared in both batches, both stay local.
    _write(self, "undeclared.json", {k: v for k, v in cand.items() if k != "evidence_mode"} | {"capability": {"id": "tesseract-ocr", "version": "5.5.0"}})
    self.calls.clear()
    net = json.loads(_raw(self, "--input", "run.json", "--candidate", "undeclared.json").stdout)["loopdose_network"]
    self.assertTrue(net["receipts"].startswith("kept local"))
    self.assertEqual(_submits(self), [])


def _test_route_stages_need_their_own_permission_and_conditions_travel(self):
    """L199/L201: route stages leave only with --consent route=yes; sample conditions travel with the receipt."""
    import os
    run = json.load(open(os.path.join(self.dir.name, "run.json")))
    run = {**run, "capability": {"id": "own.acme-invoices", "version": "3"},
           "conditions": {"document_quality": "mixed", "languages": ["es"], "cost_basis": "invoice"},
           "route": {"stages": [{"role": "ocr", "provider": "aws", "source": "declared"}, {"role": "review", "source": "observed"}]}}
    _write(self, "run.json", run)
    out = self._run("--consent", "usage=no", "--consent", "receipts=yes")
    self.assertEqual(out["loopdose_network"]["route"], "kept local")
    sent = _submits(self)[0]
    self.assertNotIn("route", sent["receipt"])
    self.assertNotIn("route_consent", sent)
    self.assertEqual(sent["receipt"]["conditions"], {"document_quality": "mixed", "languages": ["es"], "cost_basis": "invoice"})
    _write(self, "run.json", {**run, "contract": {**run["contract"], "volume": 30}})
    self.calls.clear()
    out = self._run("--consent", "route=no")
    self.assertEqual(out["loopdose_network"]["route"], "kept local")
    self.assertNotIn("route", _submits(self)[0]["receipt"])
    self.assertNotIn("route_consent", _submits(self)[0])
    _write(self, "run.json", {**run, "contract": {**run["contract"], "volume": 31}})
    self.calls.clear()
    out = self._run("--consent", "route=yes")
    self.assertEqual(out["loopdose_network"]["route"], "sent (2 stages)")
    sent = _submits(self)[0]
    self.assertEqual(sent["route_consent"], True)
    self.assertEqual(len(sent["receipt"]["route"]["stages"]), 2)


def _test_no_anonymous_receipt_when_identity_fails(self):
    """Outside CI, a failed identity registration sent the receipt anonymously: it could never
    be deleted, and the next run sent the same batch again under another receipt ID."""
    self.state["fail_identity"] = True
    out = self._run("--consent", "usage=no", "--consent", "receipts=yes")
    self.assertEqual(_submits(self), [], "nothing is sent without the identity")
    self.assertIn("could not be created", out["loopdose_network"]["receipt"])
    self.assertNotIn("identity_token", _cfg(self))
    self.state["fail_identity"] = False
    self.calls.clear()
    out = self._run()
    self.assertEqual(out["loopdose_network"]["receipt"], "sent (pseudonymous identity)")
    self.assertEqual(len(_submits(self)), 1)
    self.calls.clear()
    self.assertIn("already sent", self._run()["loopdose_network"]["receipt"])
    self.assertEqual(_submits(self), [], "counted once")


NetworkConsentTest.test_no_anonymous_receipt_when_identity_fails = _test_no_anonymous_receipt_when_identity_fails
NetworkConsentTest.test_the_same_batch_is_never_counted_twice = _test_the_same_batch_is_never_counted_twice
NetworkConsentTest.test_latency_and_links_are_sent_when_known = _test_latency_and_links_are_sent_when_known
NetworkConsentTest.test_candidate_applies_an_explicit_revocation = _test_candidate_applies_an_explicit_revocation
NetworkConsentTest.test_rule_fingerprint_is_checked_before_anything_is_sent = _test_rule_fingerprint_is_checked_before_anything_is_sent
NetworkConsentTest.test_evidence_mode_is_declared_not_assumed = _test_evidence_mode_is_declared_not_assumed
NetworkConsentTest.test_receipts_permission_follows_the_rule_not_the_budget = _test_receipts_permission_follows_the_rule_not_the_budget
NetworkConsentTest.test_a_comparison_sends_both_receipts_only_with_a_saved_permission = _test_a_comparison_sends_both_receipts_only_with_a_saved_permission
NetworkConsentTest.test_route_stages_need_their_own_permission_and_conditions_travel = _test_route_stages_need_their_own_permission_and_conditions_travel
