# Loopdose receipt on OpenTelemetry

Format 0.1. It follows the OpenTelemetry GenAI convention for
[`gen_ai.evaluation.result`](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/registry/events/gen_ai.evaluation.result.md),
which is still marked Development. When the convention changes, this format follows it.

## What is emitted

One span per recorded provider call, in the operator's own OpenTelemetry pipeline. Nothing goes to Loopdose.

| Where | Key | Value |
| --- | --- | --- |
| Call span | name | the method called, e.g. `ocr.process` |
| Call span | `gen_ai.provider.name` | provider given by the operator, e.g. `mistral` |
| Call span | `loopdose.method` | same as the span name |
| Call span | `loopdose.cost_micros`, `loopdose.currency` | the cost of the call in millionths of USD (default) or EUR, when known |
| Call span | `gen_ai.usage.cost` | the same cost in dollars, only when the currency is USD; Langfuse and Braintrust show it as the call's cost |
| Call span | `error.type` | exception class, when the call failed (never the message) |
| Event `gen_ai.evaluation.result` | `gen_ai.evaluation.name` | `loopdose.contract.` + the first 12 hex characters of the contract fingerprint |
| Event | `gen_ai.evaluation.score.value` | `1.0` accepted, `0.0` rejected |
| Event | `gen_ai.evaluation.score.label` | `pass` or `fail` |
| Event | `loopdose.contract_fingerprint` | `sha256:` of the canonical Task Contract |
| Event | `loopdose.acceptance` | `explicit` (checked by a rule or by the operator) or `inferred` (from behaviour) |
| Event | `gen_ai.provider.name`, `error.type` | repeated so the event can be read on its own |

There is one verdict per call, and so one score per call, because tools such as Langfuse and Braintrust
count each score against the customer's quota. A call that raised is always `fail`.

## Where the event goes

- If the verdict is known when the call returns (a `judge` function, or an error), the event is added to
  the call span itself, as the convention recommends.
- If the verdict comes later (`verify` or `mark`), the call span is already closed. The event then goes in a
  short child span named `loopdose.evaluation` in the same trace. Tools that read span events, such as
  Braintrust, still attach the score to that trace.

Braintrust documents that it maps this event to `scores.<name>` when the value is between 0 and 1. The
cost is in `loopdose.*` attributes because the convention has no cost attribute. Langfuse, Braintrust,
CloudWatch and Dash0 have not yet been tested against live accounts.

## What is never emitted

Arguments, documents, model outputs, references, error messages and the contract text. The fingerprint
identifies the contract without revealing it.
