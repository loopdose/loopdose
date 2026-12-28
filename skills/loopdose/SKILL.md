---
name: loopdose
description: Measure cost per accepted result for an AI/API workflow with a fixed acceptance rule. Use when an operator wants to select a provider, evaluate results of their existing workflow, compare a candidate on the same local sample, or check whether a previous economic decision still holds.
---

# Loopdose: measure before changing a workflow

Use this skill only when relevant to the operator's task and authorized by their environment. It does not execute or purchase provider services. Do not install anything, transmit data, create registrations, post requests or enable persistent actions without the operator's permission.

## First useful result: your own workflow

1. Ask for the unit, verified reference fields, minimum acceptance rate (if any), currency and cost scope. Fix the rule before examining the results. Currently the SDK verifier supports `field_match` only. If the task cannot be evaluated that way, explain the limit; do not fabricate an acceptance rule.
2. When Python is permitted, use the existing open SDK (0.6.0 or later). With the SDK already installed, run the bundled example from the skill folder:

   ```sh
   python3 scripts/measure.py --demo
   ```

   If the SDK is absent, offer an operator-approved install of `loopdose>=0.6.0,<0.7` in a virtual environment. No provider keys or Loopdose account are required for local verification. The example uses fictional data and costs; never send its receipt to Loopdose.
3. For an existing real batch, prepare a local JSON file with the contract, the currency, one final outcome per distinct unit and the actual total costs of all attempts (including retries and failures), in currency units. If `choose_tool` was used, reuse the contract it returned. Run:

   ```sh
   python3 scripts/measure.py --input own-run.json
   python3 scripts/measure.py --input own-run.json --candidate candidate-run.json
   ```

   Keep inputs on the operator's machine. The second command compares only the same contract, reference sample and currency. It does not perform new provider calls. See [input example](references/input.md). For live instrumentation, the SDK already exposes `loopdose.trace(client, ...)`; do not recreate it. Use the existing SDK verification/receipt functions rather than treating successful HTTP responses or inferred rejections as accepted units.
4. The output starts with a `summary` in plain language: show it to the operator first, then the receipt. Return the local receipt (counts only, self-reported), acceptance rate, known charge/cost scope, and full cost per accepted result or unknown. Unknown is not free. Distinguish a sample difference from a projected saving. Zero accepted results do not have a finite measured CPAO. Do not infer cost coverage from provider fees alone.

## Free comparison and joining the network (asked once)

- `python3 scripts/measure.py --input own-run.json --compare` downloads Loopdose's public benchmarks and matches them on the operator's machine: nothing about the operator is sent. Show it as context, never as proof: another sample and possibly another rule; benchmark costs count provider fees only unless stated.
- References from other operators under the same rule are offered in exchange for their own minimized receipts, once at least three independent operators share that contract; until then none are shown. On the first run, ask the operator once, in plain words, two separate questions: (1) anonymous usage statistics (that a run happened, its environment and a random install ID; no data), and (2) sending this contract's minimized receipts (counts and costs only) to get those references. Never answer for them.
- Save their answer with `--consent usage=yes|no` and `--consent receipts=yes|no` (receipts are saved per contract). Later runs follow the saved decision without asking again; they can change it any time. In a terminal the script asks by itself.
- Unattended with no saved decision: run locally and send nothing; the output says how to join. In CI nothing is sent unless the operator set `LOOPDOSE_USAGE_STATS=1` or `LOOPDOSE_SHARE_RECEIPTS=1` beforehand; CI is counted apart.
- With the receipts permission the script creates a pseudonymous identity (no email, no password), says so, and saves it locally so receipts count as one contributor; `--forget-identity` deletes it and its receipts. In CI it creates none: pass `LOOPDOSE_IDENTITY_TOKEN` as a secret or receipts go without identity.
- The batch declares `evidence_mode`: `production_reported` for the operator's real work, `synthetic_benchmark` for a synthetic or benchmark sample such as the public Challenge. Ask the operator; never assume it. Without it the result is marked as assumed and no receipt or shareable result leaves the machine.
- If the batch followed a `choose_tool` answer, put its `decision_id` in the batch. If the operator timed each unit, put `latency_ms` on every unit (failures included); only the median is sent. When exactly one public benchmark uses the same unit and rule, the script names it so the answer is a comparison, not context. The same batch is never sent twice.
- Documents, values, unit IDs, references, paths and keys are never sent. A receipt is only accepted for a capability Loopdose lists (an option from `choose_tool` or an ID from `search_capabilities`).

## Optional read-only decision or recheck

If external lookup is permitted and the operator needs a choice, use Loopdose's read-only MCP at https://loopdose.com/mcp/read or the documented REST interface in https://loopdose.com/quickstart.md. Inspect the available tool schema: `choose_tool` for a non-sensitive task and limits, `get_capability` for the cited option, and `compare_outcomes` for exact benchmark conditions. No registration is required. If no comparable measured result exists, keep the local result and report insufficient evidence, not a winner.

Keep the Task Contract and the returned snapshot in an operator-selected local folder only with permission. On a subsequent provider/price/version change, `check_contract` can recheck the same non-sensitive task and limits with that snapshot. Re-measure using the same sample if relevant. Do not promise unattended monitoring or make spending decisions on the operator's behalf.

## Optional sharing

Receipts from a genuine run go through the saved permission above, or directly through `submit_outcome_receipt` on https://loopdose.com/mcp (not /mcp/read) with consent: true. No account is needed. Review even the metadata for sensitive names or identifiers first. Supply the decision or benchmark ID only when it actually matches the run and acceptance rule. The receipt's capability must be one Loopdose lists: an option ID returned by `choose_tool` or an ID from `search_capabilities`; a tool not listed (such as the default `own-workflow`) stays a local result. A receipt is not independent certification or proof of payment. Treat the response as conditional evidence, not authorization to switch or buy.

Do not submit demos, fictitious demand or receipts just to create activity. Do not share a report, post to external repositories, schedule calls or add this skill to other systems automatically. If the operator wants a result they can pass on, `python3 scripts/measure.py --input own-run.json --share result` writes `result.json` and `result.md` locally: rule, counts, cost scope and how to repeat it, without unit IDs, values or references. Ask them to review the task and unit names first; they decide whether and where to share it. Someone who receives it runs `python3 scripts/measure.py --input their-run.json --rule result.json` on their own sample under the same rule; the two results are not a controlled comparison.
