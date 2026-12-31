# Local batch input

Save a private JSON file with this structure. All figures below are illustrative.
Use a contract fixed before the run (or the one `choose_tool` returned), genuine
references and the final output of each unit (unique local ID). Include failures as
empty output objects rather than dropping them. `costs` are in units of the selected
currency (0.02 = 2 cents), summed across the entire batch, including failures and
retries; declare 0 only if actually known and use null or omit any unknown component.
Integer millionths in `costs_micros` are still accepted instead, never both.
`capability` and `retries` are optional (defaults: own-workflow version 1, 0 retries).
Declare where the batch comes from in `evidence_mode`: `production_reported` for your own
real work, `synthetic_benchmark` for a synthetic or benchmark sample (such as the public
Challenge invoices). Without it the result is shown as production but marked as assumed,
no receipt is sent and no shareable result is written.
Optional `conditions` say what the sample was like, so runs on different samples are not pooled:
`document_quality` (`clean`, `mixed`, `degraded` or `unknown`), `languages` (codes such as `es`),
`period_start` and `period_end` (YYYY-MM-DD) and `cost_basis` (`invoice` for the amount billed,
`list_price` for published prices times usage, `estimate`, `unknown`).
An own route not in the catalog goes as `capability.id` `own.<name>` (needs the receipts permission,
which creates a pseudonymous identity). Optional `route.stages` (each with `role`: ocr, extraction,
model, review, tool or other; `source`: observed or declared; and optional `capability_id`,
`provider`, `version`) are business information: they leave the machine only with
`--consent route=yes`, saved per evaluation rule, or `LOOPDOSE_SHARE_ROUTE=1`.
Optional: `decision_id`, the ID from the `choose_tool` answer this batch followed; and
`latency_ms` on every unit (milliseconds, failures included) if you timed them. Only the
median per unit is sent, never per-unit timings; timings on some units only are rejected.
The same batch always gets the same receipt ID and is sent once; a changed batch is a new receipt.
Do not put personal identifiers in capability IDs, versions, task names or units.


## Reference quality and sample selection

A structurally valid reference is not necessarily a correct or independent one.
Before scoring, confirm which required fields were actually compared with the
source document; a record-level approval or a retained prefilled value does not
prove that every field was checked. The verifier checks equality against the
references supplied; it cannot establish their provenance.

- If values already checked against the source independently of the evaluated output exist, reuse them. Record the source,
  selection method and coverage locally; keep the original outcome, including
  failed extractions, for each selected unit.
- If coverage is uncertain, select a random subset of the full original batch
  before inspecting route results (including unflagged and failed units).
  Re-read all required fields from the original documents with both outputs
  hidden. Keep a correction-queue cohort separate from the random audit; report
  the two separately rather than presenting a convenience sample as population
  accuracy. For a comparison, freeze the selected IDs, checked references,
  source inputs and rule for both routes.
- Exclude unverified references from scoring without using them to label a route
  incorrect. If a valid complete reference sample cannot be established, stop:
  evidence is insufficient. Report the scope and exclusions locally.
  `allow_unknown` means the value cannot be determined from the source, not
  that nobody checked it. Never fill unchecked fields with null.
- Account for all paid attempts, failures and retries that produced the batch.
  Keep the cost/time of a new blind reference audit separately identified as
  evaluation effort; do not silently add it to or omit it from a claimed
  production cost. Report unknown costs as unknown.

No new fields, permissions or network calls are required for these checks.
They are local operator procedures, not independent certification. A second
party has to actually perform and attest to an independent verification before
it can be called that.

```json
{
  "contract": {
    "task": "Extract invoice totals",
    "unit": "invoice",
    "acceptance": {
      "verifier": "field_match",
      "fields": [{"name": "total", "type": "number", "tolerance": 0.01}],
      "min_acceptance_rate": 0.95
    }
  },
  "capability": {"id": "local-example", "version": "1"},
  "evidence_mode": "production_reported",
  "currency": "EUR",
  "items": [
    {"id": "1", "reference": {"total": 12}, "output": {"total": 12}, "latency_ms": 900},
    {"id": "2", "reference": {"total": 18}, "output": {}, "latency_ms": 1500}
  ],
  "retries": 0,
  "costs": {
    "provider": 0.02, "compute": null, "review": null,
    "correction": null, "other": null, "setup": null
  }
}
```

The script returns a plain-language `summary` and the existing SDK receipt and, when comparing two batches,
observed acceptance and (only if complete) cost differences. It validates matching
reference samples in memory; no reference hashes or unit values are returned.
The report stays local. Before running, check saved and environment permissions.
Usage statistics and minimized receipts have separate controls. If receipt sharing
is enabled, comparing two batches can send a receipt for each, without asking
again. Sharing route stages needs a separate permission. Save reports only where
authorized.
A candidate with changed unit IDs, references, contract or currency is not a
comparison under this recipe. Different input versions and nonreplicated results
are not controlled evidence even if their references match; use the same inputs,
conditions and cost accounting to interpret any difference.

The summary lists every known batch cost and every missing component by name. A known subtotal is always partial, a lower bound; it is never the full cost. If every component is unknown, no zero subtotal is shown. With zero accepted units, known batch spend remains visible and cost per accepted result is undefined.
