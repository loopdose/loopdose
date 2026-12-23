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
