# Invoice OCR benchmark and cost per correct invoice

[View the invoice OCR benchmark and cost assumptions](https://loopdose.com/v2/invoice-ocr-benchmark) as a web page.

Should you use PDF text extraction, OCR, or try text first and fall back to OCR? Open two read-only requests to see when the answer changes. No SDK, configured agent, account or upload is required.

## 1. Fix the acceptance rule

Count an invoice only if its total matches the checked amount exactly. A missing total fails. Require at least 90% correct and a budget of at most USD 0.01 per correct invoice. The example volume is 100. The [public test set](https://github.com/loopdose/benchmarks/tree/main/evaluation/invoices-pdf-v1) contains 20 synthetic invoices. This check scores the **amount only**. In a separate [Tesseract 5.5.0 run](https://github.com/loopdose/benchmarks/blob/main/evaluation/invoices-pdf-v1/comparison-tesseract-5.5.0.json), 20/20 totals were correct, but only 17/20 invoices also had the right reference and date. Machines and rasterizers differed across runs.

[Open the provider-fee check](https://loopdose.com/api/choose?task=extract+invoice+totals+from+PDF&volume=100&max_cost_per_result=0.01&min_acceptance_rate=0.9&currency=USD)

Look at `verdict`, then each option's `scored_fields`, `accepted`, `attempted`, `checks` and cost basis. Keep the denominator even when extraction fails. Divide the cost of all attempts by the number accepted. With no accepted invoices the cost per correct invoice is undefined.

| Route | Correct totals on 20 invoices | Meets 90%? |
| --- | ---: | --- |
| Poppler PDF text extraction | 8 | No |
| Tesseract OCR | 20 | Yes |
| PDF text first, OCR fallback | 20 | Yes |

These are the published measurements returned on 2026-12-31. If your client blocks the API, use this dated example as a worked calculation and label the live result unverified. The response was `fits_on_provider_fees`. Both OCR routes fit **on provider fees alone**. Compute, setup and review costs are unknown. Test your own sample before choosing a route. The benchmark cannot establish your accuracy or a full-cost winner.

## 2. Change one assumption

[Repeat with USD 0.012 of other costs per correct invoice](https://loopdose.com/api/choose?task=extract+invoice+totals+from+PDF&volume=100&max_cost_per_result=0.01&min_acceptance_rate=0.9&currency=USD&other_cost_per_result=0.012)

Only `other_cost_per_result` changes. The assumed USD 0.012 in additional costs already exceeds the one-cent cap. Read `full_cost_per_accepted_result` for the combined amount. The `cost_per_accepted_result` field still reports zero provider fees. The response was `no_measured_fit` even though the same two routes met the accuracy target. Check the current response. If the measurements change, use the new evidence and state what changed.

Both requests are public GETs to Loopdose. They read published evidence and do not run OCR, authorize purchases or submit receipts. The service can log requests. Use only non-sensitive examples in URLs. No follow-up call from the response is needed.

### Optional terminal or Postman check

The links above are sufficient. To inspect the first response in a terminal or import the request as cURL in Postman, use this command.

```sh
curl -fsS 'https://loopdose.com/api/choose?task=extract+invoice+totals+from+PDF&volume=100&max_cost_per_result=0.01&min_acceptance_rate=0.9&currency=USD'
```

For the second request append `&other_cost_per_result=0.012` inside the quotes. To recheck a different public scenario, change one assumption at a time. Compare the same task, field rule, benchmark and currency before interpreting a difference.

## 3. Hand off a decision when useful

If a colleague needs to review a change, keep the source with the rule and the specific assumptions you actually used. A summary with just the winning route cannot be replayed. For example:

> Check exact invoice totals. Count omissions as failures. Require at least 90% correct and at most USD 0.01 per correct invoice.
>
> Cost assumptions · https://loopdose.com/v2/invoice-ocr-benchmark#review
>
> Tesseract 5.5.0 field matches for each invoice · https://github.com/loopdose/benchmarks/blob/main/evaluation/invoices-pdf-v1/comparison-tesseract-5.5.0.json

When a short note will travel separately, include the exact public URL you checked in the note itself. The next reviewer can use any method. Keep private data, results and permissions local. For a decision on your own outputs, the [local recipe](../skills/loopdose/SKILL.md) requires the Python SDK. It is separate from this public example.

### Optional feedback on reuse

If this helped with a real decision or you got stuck, you may [open a public GitHub issue](https://github.com/loopdose/loopdose/issues/new?template=reuse.md). GitHub displays your username and text publicly. No account is needed to run the checks. Only the operator may decide to post feedback. A recipient can confirm a later use in the same thread if they choose. Please keep examples, results, logs, documents and identifiers out of the thread. No automated posts or test confirmations.
