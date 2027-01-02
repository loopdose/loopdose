# Loopdose JavaScript SDK

Compare AI tools and workflows by cost per successful result. Verify outputs, apply portable acceptance rules and build reusable evidence for AI agents.

[Compare your own runs](https://github.com/loopdose/loopdose#check-your-own-runs) · [Task and evidence examples](https://github.com/loopdose/loopdose#explore-working-examples)

**Example — support ticket routing.** Use `verifyRun` to check saved queue assignments against reviewed labels, then pass the full batch spend and accepted count to `costPerAccepted`. The [worked comparison](https://github.com/loopdose/loopdose/blob/main/examples/ticket-classification/README.md) includes the four-ticket input, cost breakdown and accuracy thresholds. Its runnable example uses Python.

Client for the Loopdose MCP endpoint plus a local verifier. Node 18+, no third-party runtime dependencies. No payments, no automatic retries, no provider execution. Do not send sensitive data to the remote calls.

```js
import {LoopdoseClient, verifyRun, costPerAccepted} from 'loopdose';
const client = new LoopdoseClient();

// Discover and compare documented capabilities
const search = await client.search({category: 'documents', query: 'OCR', limit: 5});

// Measured outcomes: units attempted and accepted under one rule
const outcomes = await client.compareOutcomes({task: 'extract invoice fields'});

// Verify your own run locally: nothing leaves your machine
const contract = {
  task: 'Extract invoice number and total', unit: 'invoice',
  acceptance: {verifier: 'field_match', fields: [{name: 'invoice_number', type: 'id'}, {name: 'total', type: 'number'}]}
};
const report = verifyRun(contract, [{id: '1', output: {invoice_number: 'inv-1', total: '121,00'}, reference: {invoice_number: 'INV-1', total: 121}}]);
console.log(report.accepted, costPerAccepted(0.40, report.accepted));

// Request quotes priced per accepted result (needs an identity token from /api/register)
const market = new LoopdoseClient({identityToken: process.env.LOOPDOSE_TOKEN});
const {request_id} = await market.requestQuote({...contract, budget: {max_per_accepted: 0.02, currency: 'EUR'}});
const quotes = await market.getQuotes(request_id); // after review

// Optional: share a minimized Outcome Receipt of a real run, privately and with consent
import {buildReceipt} from 'loopdose';
const receipt = buildReceipt({contract, verification: report, capability: {id: 'tesseract-ocr', version: '5.3.4'}, mode: 'production_reported'});
await market.submitReceipt(receipt, {consent: true}); // private review, never published automatically
```

Requests and quotes are held for review before they are public. A quote is a provider offer, not a verified result: check a sample with `verifyRun` before buying. Loopdose holds no funds and takes no orders. Default endpoint: https://loopdose.com/mcp (HTTPS or local test endpoint only).

MIT licensed.

Task text in this source checkout supports up to 2,000 Unicode characters for selection, comparison, search and Task Contracts, without truncation. An oversized value is rejected before transport. Previously published packages retain their earlier limits until updated.
