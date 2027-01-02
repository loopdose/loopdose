# Loopdose Python SDK

Measure the cost per successful result of AI models, APIs and workflows. Verify outputs locally, compare alternatives under the same acceptance rules and generate reusable economic evidence.

[Compare your own runs](https://github.com/loopdose/loopdose#check-your-own-runs) · [Task and evidence examples](https://github.com/loopdose/loopdose#explore-working-examples)

**Example — support ticket routing.** Use the [offline ticket comparison](https://github.com/loopdose/loopdose/blob/main/examples/ticket-classification/README.md) to score saved queue assignments against reviewed labels. It reports the fraction correct and total batch spend per correct ticket, including retries and human review. Run it from a checkout with Python 3.9+.

The Python SDK includes a local verifier and a client for the Loopdose MCP endpoint. It requires Python 3.9+ and has no runtime dependencies. The MCP client does not make payments, retry automatically or execute providers. Keep sensitive data out of remote calls.

```python
from loopdose import Client, verify_run, cost_per_accepted

client = Client()
client.search(query="OCR", category="documents", limit=5)

# Measured outcomes: units attempted and accepted under one rule
client.compare_outcomes(task="extract invoice fields")

# Verify your own run locally: nothing leaves your machine
contract = {
    "task": "Extract invoice number and total", "unit": "invoice",
    "acceptance": {"verifier": "field_match", "fields": [
        {"name": "invoice_number", "type": "id"}, {"name": "total", "type": "number"}]},
}
report = verify_run(contract, [{"id": "1", "output": {"invoice_number": "inv-1", "total": "121,00"},
                                "reference": {"invoice_number": "INV-1", "total": 121}}])
print(report["accepted"], cost_per_accepted(0.40, report["accepted"]))

# Request quotes priced per accepted result (needs an identity token from /api/register)
market = Client(identity_token="...")
req = market.request_quote({**contract, "budget": {"max_per_accepted": 0.02, "currency": "EUR"}})
market.get_quotes(req["request_id"])  # after review
```

Requests and quotes are held for review before they are public. A quote is a provider offer, not a verified result: check a sample with `verify_run` before buying. Loopdose holds no funds and takes no orders. Default endpoint: https://loopdose.com/mcp.

MIT licensed.

## Measure providers on your own sample (new in 0.3.0)

When no published measurement matches your task, measure it yourself in one call: your contract,
1 to 50 of your documents with their correct values, and 2 to 4 providers with **your own API keys**.
Everything runs on your machine: documents, correct values and keys are never sent to Loopdose.

```python
from loopdose import Runner, measure_sample
from loopdose.providers import mistral_ocr, azure_invoice, textract_expense

contract = {"task": "Extract invoice number, date and total", "unit": "invoice",
            "acceptance": {"verifier": "field_match", "min_acceptance_rate": 0.95,
                           "fields": [{"name": "invoice_number", "type": "id"},
                                      {"name": "date", "type": "date"},
                                      {"name": "total", "type": "number"}]}}
samples = [{"id": "f1", "document": "invoices/f1.pdf",
            "reference": {"invoice_number": "A-17", "date": "2026-03-04", "total": 118.50}}]  # ... up to 50

report = measure_sample(contract, samples, [
    mistral_ocr(MISTRAL_KEY, cost_per_call=0.003),             # the price YOU pay per document
    azure_invoice(AZURE_ENDPOINT, AZURE_KEY, cost_per_call=0.01),
    textract_expense(AWS_KEY, AWS_SECRET, "eu-west-1", cost_per_call=0.01, currency="USD"),
    Runner("my pipeline", my_extract_function, cost_per_call=0),  # any function returning the fields
], extra_costs={"review": 0.002})                                 # per document, to make the cost complete

for r in report["results"]:
    print(r["runner"], r["acceptance_rate"], r["cost"]["per_accepted"], r["errors"][:1])
print("best:", report["best"], "-", report["best_basis"])
```

You get, per provider: accept rate under your rule, per-field match rates, provider and total cost,
cost per accepted result, latency and any errors (a failed call counts as a rejected document).
Optionally share only the counts and costs with `Client().submit_receipt(receipt, consent=True)` using
`result["receipt"]`, and get your position next to published measurements.

The built-in provider runners are experimental: written against each provider's public API documentation
and tested with recorded response shapes, not yet against live accounts. Set `field_map` if your fields
differ from invoice number, date and total. Check each provider's terms before publishing results.

## Trace the calls you already make (new in 0.4.0)

Costs are in USD unless you pass `currency="EUR"` (the default was EUR before 0.5.0). With USD, spans also carry
`gen_ai.usage.cost` in dollars, which Langfuse and Braintrust show as the call's cost.


`trace` wraps the provider client you already use. Each call records its method, latency, error class, cost
and a verdict under your contract. It never records arguments, documents, outputs or error messages. The
report stays local, and it is useful from the first call.

```python
import loopdose

t = loopdose.trace(mistral_client, provider="mistral", contract=contract, capability="mistral-ocr",
                   cost_per_call=0.003, methods=["ocr.process"])   # only these methods are recorded
res = t.client.ocr.process(model="mistral-ocr-latest", document=doc)   # same client, same call
t.verify(t.last, output=my_fields(res), reference=known_values)       # field_match under your rule
# or t.mark(t.last, accepted=True) when you know the result was used, or judge=fn(result) at trace time

print(t.report())   # calls, units, retries, errors, accepted, rejected, spend, spend on rejected, cost per accepted
print(t.report(snapshot=choose_tool_snapshot)["alternative"])   # a cheaper measured option, only from a snapshot you have
open("loopdose-report.md", "w").write(t.export("md"))   # or "json"; "csv" gives one row per call
```

**Operator report.** `report()` says what was bought (provider, capability, optional `decision_id` from
`choose_tool`), under which rule (verifier, field names, minimum), whether it passed, what it cost, how many
verdicts were explicit or inferred, and the alternative if you pass a snapshot. `export("json" | "md" | "csv")`
turns it into a file you can keep or hand to an auditor. It holds counts, costs and verdicts only: no inputs,
outputs, task text or secrets. The cost the tracer knows is the provider fee, so `cost_basis` is
`provider_fees_only` and cost per accepted is a lower bound, not the full cost.

**Implicit signals.** When the same input goes to the same provider again (a retry), or to another
provider traced with the same `loopdose.TraceSession()` (a switch), the earlier call is recorded as rejected
and marked `inferred`. A retry is not a new unit: the earlier call counts as a retry and its cost stays in
that unit's cost. Running an accepted unit again is a new run, not a retry. `t.corrected(call)` records that a person had to fix the result. An inferred verdict
never replaces one you gave. Turn the detector off with `infer=False`. The input fingerprint used for this
stays in memory and is never written to records, reports, receipts or spans.

An error always counts as a rejected result. Cost per accepted is given only when every cost is known
and every call has a verdict. Each call gets one verdict. `t.receipt(version=...)` builds an Outcome
Receipt with one unit per judged final call, its retries and the cost of all of them; unjudged calls are left
out, and `report()["receipt_scope"]` shows exactly what the receipt covers. Sharing it with Loopdose is a
separate step you take yourself.

**OpenTelemetry.** Pass your tracer (`tracer=...`) or `otel=True` with `opentelemetry-api` installed. Each
call becomes a span in your own pipeline, and each verdict becomes a standard `gen_ai.evaluation.result`
event, which tools such as Langfuse, Braintrust, CloudWatch or Dash0 can read. See
[docs/otel-receipt.md](../docs/otel-receipt.md) for the exact format. Nothing is sent to Loopdose.

**Code scorer.** `loopdose.scorer.contract_scorer(contract)` turns the same rule into a scorer that evaluation
tools can run: 1 when every field matches, otherwise 0, with the wrong fields listed. It takes `output` and
`expected` (Braintrust) or `expected_output` (Langfuse experiments: wrap the result in `langfuse.Evaluation`).

Task text in this source checkout supports up to 2,000 Unicode characters for selection, comparison, search and Task Contracts, without truncation. An oversized value is rejected before transport. Previously published packages retain their earlier limits until updated.
