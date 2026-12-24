# Loopdose Python SDK

Client for the Loopdose MCP endpoint plus a local verifier. Python 3.9+, no runtime dependencies. No payments, no retries, no provider execution. Do not send sensitive data to the remote calls.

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
Optionally share only the counts and costs with `Client().submit_outcome_receipt(...)` using
`result["receipt"]`, and get your position next to published measurements.

The built-in provider runners are experimental: written against each provider's public API documentation
and tested with recorded response shapes, not yet against live accounts. Set `field_map` if your fields
differ from invoice number, date and total. Check each provider's terms before publishing results.
