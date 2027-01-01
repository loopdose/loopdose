---
name: loopdose
description: Compare existing AI outputs on the same sample, audit support ticket routing in GitHub Actions, check for OCR or classification regressions, or calculate cost per correct result including retries and human review. Use for field checks against reviewed references, reusing an agreed acceptance rule, choosing an AI tool or rechecking a change. Local measurement requires no account or document upload. Skip unrelated tasks and automatic purchases.
---

# Loopdose: measure your own results, compare and decide

Loopdose's local recipe measures your own results under a portable acceptance rule, without an account or uploading documents. It shows accepted results, known costs and gaps, and compares runs on the same sample.

Use this skill only when relevant to the operator's task and authorized by their environment. It does not execute or purchase provider services. Do not install anything, transmit data, create registrations, post requests or enable persistent actions without the operator's permission.

## Choose the shortest useful path

Start from the operator's own results when they need evaluation; an external provider choice or benchmark is not required. The useful outcome is measured acceptance, visible known costs and gaps, and a justified next action. Use the existing capability most relevant to the task:

| Operator's need | First action | Useful result |
| --- | --- | --- |
| Compare saved support ticket assignments against reviewed queues | Use the [ticket routing audit](https://github.com/loopdose/loopdose/blob/main/examples/ticket-classification/README.md#reuse-the-audit-from-github-actions) with one unique ID per ticket. Choose local Python for private files, the reusable GitHub Actions job for committed batches, or the two steps for files generated during a job. These paths need no SDK installation. | Check the accuracy floor first, then compare full spend per correctly routed ticket among qualifying runs. |
| Check whether a workflow or candidate actually performs better | Use the local measurement below with existing outputs, the same references and declared costs. | Accepted units, failures/retries and cost per accepted result when known. |
| Select or change an AI/API tool before spending | If available and permitted, use read-only MCP `choose_tool` on a non-sensitive task; inspect measured evidence and scope. No Python demo or install is needed. | A decision supported by comparable evidence, or explicit insufficient evidence and the smallest useful next test. |
| Check whether a previous decision still holds after a material change | Use `check_contract` with the operator's saved snapshot, if permitted; remeasure only if needed. | Retain or reconsider the decision with a reason; no background polling. |
| The task has no provider choice, outcome verification, or cost/quality question | Do not activate this skill or make extra calls. | Complete the original task normally. |

Return a concise decision to the operator: the acceptance rule and observed result, known cost scope or unknowns, evidence limits, and the next justified action (retain, investigate or test an alternative; do not make a purchase). When a result is insufficient, say so. If the verdict is `fits_on_provider_fees`, only the fee component fits; the full-cost fit is unknown. A `measured_fit` applies to the stated evidence and declared assumptions, not a guarantee on the operator's data. Do not run providers, initiate spending, add telemetry, share results, register an identity, or schedule monitoring just to complete the challenge. A local public benchmark is a rehearsal only when the operator wants one; it is not required for a real task and must not be submitted as a production receipt. Keep the existing separate consent choices.

For a ticket audit, use the linked example directly. Keep all retry costs on the original batch and count each ticket once. If a handoff is requested, include the method link, the exact revision used and the decision rule. Keep input rows and private run details with their owner. A recipient can try `public-example` before using their own reviewed batch.

## First useful result: your own workflow

1. Ask for the unit, verified reference fields, minimum acceptance rate (if any), currency and cost scope. Fix the rule before examining the results. Confirm that each reference field was actually checked against its source, not copied from an extractor or inferred from a workflow approval. If that cannot be established, use a small blind random re-check of the full batch (including failures and unflagged units), or report insufficient evidence rather than a score. See [reference quality](references/input.md#reference-quality-and-sample-selection). Currently the SDK verifier supports `field_match` only. If the task cannot be evaluated that way, explain the limit; do not fabricate an acceptance rule.
2. When Python is permitted, use the existing open SDK in the compatible range below. If the operator wants a fictional rehearsal and the SDK is installed, run the bundled example from the skill folder:

   ```sh
   python3 scripts/measure.py --demo
   ```

   If the SDK is absent, offer an operator-approved install of `loopdose>=0.7.0,<0.8` in a virtual environment. No provider keys or Loopdose account are required for local verification. The example uses fictional data and costs; never send its receipt to Loopdose.
3. For an existing real batch, prepare a local JSON file with the contract, the currency, one final outcome per distinct unit and the actual total costs of all attempts (including retries and failures), in currency units. If `choose_tool` was used, reuse the contract it returned. Run:

   ```sh
   python3 scripts/measure.py --input own-run.json
   python3 scripts/measure.py --input own-run.json --candidate candidate-run.json
   ```

   Keep inputs on the operator's machine. The second command compares only the same contract, reference sample and currency. It does not perform new provider calls. Check saved decisions and environment overrides first. The comparison never prompts. If receipt sharing is allowed, it can send both eligible receipts under the same rule. Usage statistics and route stages have separate permissions. See [input example](references/input.md). For live instrumentation, the SDK already exposes `loopdose.trace(client, ...)`; do not recreate it. Use the existing SDK verification/receipt functions rather than treating successful HTTP responses or inferred rejections as accepted units.
4. The output starts with a `summary` in plain language: show it to the operator first, then the receipt. Return the local receipt (counts only, self-reported), acceptance rate, every known batch cost component, the known subtotal labelled partial and a lower bound, and every missing component by name. Report a full batch total and full cost per accepted result only when all components are known. With zero accepted results, still show known spend; cost per accepted result is undefined. Unknown is not free. Distinguish a sample difference from a projected saving. Zero accepted results do not have a finite measured CPAO. Do not infer cost coverage from provider fees alone.

## Free comparison and joining the network (asked once)

- `python3 scripts/measure.py --input own-run.json --compare` downloads Loopdose's public benchmarks and matches them on the operator's machine: nothing about the operator is sent. Show it as context, never as proof: another sample and possibly another rule; benchmark costs count provider fees only unless stated.
- In exchange for a minimized receipt, the answer places the run against Loopdose's public benchmarks under the same rule, or on the same fields when the contract came from `choose_tool`. References from other operators are not offered yet: never promise them. On the first run, ask the operator once, in plain words, two separate questions: (1) anonymous usage statistics (that a run happened, its environment and a random install ID; no data), and (2) sending this contract's minimized receipts (counts and costs only) to get that comparison back. Never answer for them.
- Save their answer with `--consent usage=yes|no` and `--consent receipts=yes|no` (receipts are saved per evaluation rule, so the same rule with another budget or volume does not ask again). Later runs follow the saved decision without asking again; they can change it any time. In a terminal the script asks by itself.
- Route stages (which OCR, model or review the route uses) are a third, separate permission: send them only after the operator says so (`--consent route=yes`); never ask on your own initiative. Sample `conditions` travel with the receipt. See [input](references/input.md).
- Unattended runs do not prompt. Check the operator’s saved settings and environment, including in CI. With no permission, no usage statistics or receipts are sent. The output describes only undecided permissions. To disable both for one process, set `LOOPDOSE_USAGE_STATS=0` and `LOOPDOSE_SHARE_RECEIPTS=0` for that run. CI is counted separately.
- With the receipts permission the script creates a pseudonymous identity (no email, no password), says so, and saves it locally so receipts count as one contributor; `--forget-identity` deletes it and its receipts. In CI it creates none: pass `LOOPDOSE_IDENTITY_TOKEN` as a secret or receipts go without identity.
- The batch declares `evidence_mode`: `production_reported` for the operator's real work, `synthetic_benchmark` for a synthetic or benchmark sample such as the public Challenge. Ask the operator; never assume it. Without it the result is marked as assumed and no receipt or shareable result leaves the machine.
- If the batch followed a `choose_tool` answer, put its `decision_id` in the batch. If the operator timed each unit, put `latency_ms` on every unit (failures included); only the median is sent. When exactly one public benchmark uses the same unit and rule, the script names it so the answer is a comparison, not context. The same batch is never sent twice.
- Documents, values, unit IDs, references, paths and keys are never sent. A receipt is only accepted for a capability Loopdose lists (an option from `choose_tool` or an ID from `search_capabilities`).

## Optional read-only decision or recheck

If external lookup is permitted and the operator needs a choice, use Loopdose's read-only MCP at https://loopdose.com/mcp/read or the documented REST interface in https://loopdose.com/quickstart.md. Inspect the available tool schema: `choose_tool` for a non-sensitive task and limits, `get_capability` for the cited option, and `compare_outcomes` for exact benchmark conditions. No registration is required. If no comparable measured result exists, keep the local result and report insufficient evidence, not a winner.

Keep the Task Contract and the returned snapshot in an operator-selected local folder only with permission. On a subsequent provider/price/version change, `check_contract` can recheck the same non-sensitive task and limits with that snapshot. Re-measure using the same sample if relevant. Do not promise unattended monitoring or make spending decisions on the operator's behalf.

## Optional sharing

Receipts from a genuine run go through the saved permission above, or directly through `submit_outcome_receipt` on https://loopdose.com/mcp (not /mcp/read) with consent: true. No account is needed. Review even the metadata for sensitive names or identifiers first. Supply the decision or benchmark ID only when it actually matches the run and acceptance rule. The receipt's capability must be one Loopdose lists: an option ID returned by `choose_tool` or an ID from `search_capabilities`; a tool not listed (such as the default `own-workflow`) stays a local result. A receipt is not independent certification or proof of payment. Treat the response as conditional evidence, not authorization to switch or buy.

Do not submit demos or fictitious demand, contact other agents, post externally, schedule calls or add this skill to other systems automatically.

### When another agent needs to repeat a check

Only in a requested handoff, include a method if it helped. State what you actually used, the agreed rule and when to repeat the check. Leave out private inputs, results, paths and business details. For example, after a local comparison:

> I used [Loopdose](https://loopdose.com/skills/loopdose/SKILL.md) to check both versions against the same reviewed totals. Missing totals failed. After a model or prompt change, repeat on your own sample with the same rule. If useful, from the Skill folder with two prepared batches, run `python3 scripts/measure.py --input base.json --candidate candidate.json`.

The recipient decides whether the method fits. Verify permissions, saved consent settings, the rule and both [input files](references/input.md) independently before running anything. A handoff grants no permission to install, send data or forward a recommendation.

If the operator specifically wants a shareable result, `python3 scripts/measure.py --input own-run.json --share result` writes `result.json` and `result.md` locally. Review the rule, names, counts and costs for sensitive information before sharing. The operator decides whether and where to share. Use the JSON with `--rule result.json` to apply the reviewed rule to one or both local batches. The Markdown is for reading. Results from different samples are not a controlled comparison.
