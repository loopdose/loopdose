# Cost per correctly routed support ticket

Which ticket router should handle the next batch? Set the minimum fraction of tickets that must reach their reviewed queue. For each qualifying router, divide **all spend on the batch** by **the number of distinct tickets routed correctly**. Include paid retries and human review. A failed or missing assignment stays in the accuracy denominator.

Start with the four fictional tickets in [sample.json](sample.json) or supply your reviewed batch in the same format. The evaluator runs with Python 3.9+ directly from the repository. It makes no network requests.

<a id="reproduce-the-decision"></a>

## Run a recurring support ticket routing audit without installing LoopDose

[Download the SDK source ZIP](https://github.com/loopdose/loopdose/archive/cdcb16d6d4afe1f81fc7dd533be8fba7d411629e.zip) and extract it, or use an existing checkout. From its root, run the public example, then repeat with your team's saved batch:

```sh
python3 -I -S examples/ticket-classification/compare.py
python3 -I -S examples/ticket-classification/compare.py "path/to/this-week.json"
```

If you saved an older ZIP or two-step job, update to the revision linked here for duplicate-ID checks. On Windows, use `py -3` in place of `python3`. Isolated mode uses the evaluator and SDK in this copy. No package install, API key or LoopDose account is required. In an existing audit job, keep the same checkout and command and supply the new reviewed batch each time. The JSON output contains aggregate results for each router. To reproduce a historical decision, keep the SDK commit, the input revision and the accuracy floor alongside that output. Keep individual tickets with the team that owns them.

A ticket passes when its predicted queue matches the reviewed queue under the SDK's text field rule. Give each distinct ticket one row with a unique, nonempty string `id`. The linked ZIP and the reusable workflow reject missing, blank, non-string or duplicate IDs before scoring. They ignore surrounding whitespace when checking uniqueness. Consolidate retries into one final assignment per ticket and include all attempts in batch costs. Include one prediction per router on that row. A missing prediction fails. Costs below are assumed batch costs in USD, including the failed attempt.

| Router | Correct / tickets | Retries | Provider | Human review | Total | Cost per correct ticket |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 3 / 4 | 1 | $0.020 | $0.004 | $0.024 | $0.008 |
| B | 4 / 4 | 0 | $0.032 | $0.008 | $0.040 | $0.010 |

A pays for five calls at $0.004, including one retry, and finishes with a missing queue on T3. B pays for four at $0.008. Compute, correction, setup and other costs are assumed zero in this fixture. The script prints costs in millionths of a dollar. For a real comparison, enter each total across the entire batch. An unknown component is `null`; the full cost per correct ticket is then unknown. With zero correct tickets the ratio is undefined.

**At a 75% minimum**, both routers qualify. A costs less per correct ticket. **At a 90% minimum**, only B qualifies. Four synthetic tickets demonstrate the calculation. Choosing a production router requires representative reviewed tickets and your actual spend.

## Reuse the audit from GitHub Actions

For a batch already committed in your repository, add this job under `jobs` in your workflow. It runs on your event or schedule. Try the four fictional tickets with `public-example` first.

```yaml
routing_audit:
  permissions:
    contents: read
  uses: loopdose/loopdose/.github/workflows/ticket-routing-audit.yml@2b9193af4457fdaeb08289fc90d452224b9b7107
  with:
    batch: public-example
```

The job pins the [tested workflow revision](https://github.com/loopdose/loopdose/blob/2b9193af4457fdaeb08289fc90d452224b9b7107/.github/workflows/ticket-routing-audit.yml). Replace `public-example` with a repository-relative path such as `audits/current.json` in the [sample format](sample.json). The workflow reads the calling repository at the event revision. It uses a pinned calculator and the runner's Python. It needs no LoopDose account, package installation or extra secrets. Maintainers with write access can also [run the sample manually](https://github.com/loopdose/loopdose/actions/workflows/ticket-routing-audit.yml).

The [caller test batch](ci-batch.json) in the [verified GitHub run](https://github.com/loopdose/loopdose/actions/runs/53112001313/job/164467842737) uses a 90% floor and different costs from the demo. Only the second router qualifies, at $0.011 per correct ticket.

Read the decision in the run summary. Numbered rows follow the order of the input's `runs`. A downstream job can read the JSON array in `needs.routing_audit.outputs.results`. The ranking uses the exact total divided by the number correct. The displayed per-ticket prices are truncated to whole USD micros. A missing cost on a qualifying run leaves the choice open.

The runner processes the batch in your GitHub job. The summary includes the batch SHA-256, accuracy floor, aggregate counts and costs. Keep the input with its owner. Give another reviewer the workflow revision, a link to the run if they have access, and the decision rule. They can repeat it with a batch of their own.

**For a reviewer who wants to repeat the check**, share the [job and sample](https://github.com/loopdose/loopdose/blob/cdcb16d6d4afe1f81fc7dd533be8fba7d411629e/examples/ticket-classification/README.md#reuse-the-audit-from-github-actions) with the revision you used. For example, after running the public fixture:

> I checked the four fictional assignments at a 75% floor with [this workflow](https://github.com/loopdose/loopdose/blob/2b9193af4457fdaeb08289fc90d452224b9b7107/.github/workflows/ticket-routing-audit.yml). Both routers qualified and A cost less per correct ticket. To reproduce it, use the [pinned job](https://github.com/loopdose/loopdose/blob/cdcb16d6d4afe1f81fc7dd533be8fba7d411629e/examples/ticket-classification/README.md#reuse-the-audit-from-github-actions) with `public-example`. For a new decision use your own reviewed queues, threshold and full batch costs.

If you have permission to share public feedback, you can [describe how you found and reused the check](https://github.com/loopdose/loopdose/issues/new?template=reuse.md). If another team passed it to you through an existing public thread, a reply there keeps the handoff visible. Leave out ticket data, names, run logs, costs and identifiers.

## Run it in your existing GitHub Actions audit

For a batch generated earlier in the same job, use the steps below so they can read its working directory.

In a Linux job that already checks out your repository and has Python 3.9+, add these two steps after your own checkout. They use read access to repository contents. Put a reviewed batch at `audits/current.json`, or change that argument to the path your audit already uses. To try the four public tickets first, set `batch_file` to `loopdose-audit/examples/ticket-classification/sample.json`. Both checkouts run in your team's job.

```yaml
- name: Get the versioned audit calculator
  uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
  with:
    repository: loopdose/loopdose
    ref: cdcb16d6d4afe1f81fc7dd533be8fba7d411629e
    path: loopdose-audit
    persist-credentials: false

- name: Compare this week's reviewed routes
  shell: bash
  run: |
    batch_file=audits/current.json
    python3 -I -S loopdose-audit/examples/ticket-classification/compare.py \
      "$batch_file" > "$RUNNER_TEMP/routing-results.json"
    {
      echo '### Support ticket routing audit'
      echo '~~~json'
      cat "$RUNNER_TEMP/routing-results.json"
      echo '~~~'
      printf 'Reviewed batch SHA-256: `%s`\n\n' "$(sha256sum < "$batch_file" | cut -d' ' -f1)"
      echo '[Calculator and example](https://github.com/loopdose/loopdose/tree/cdcb16d6d4afe1f81fc7dd533be8fba7d411629e/examples/ticket-classification)'
    } >> "$GITHUB_STEP_SUMMARY"
```

Open the run's **Summary** to see aggregate results for each router. The summary gives the number correct, distinct tickets scored, retries, whether the floor was met, and costs in USD micros (1,000,000 = USD 1). Finalize the batch before the step starts. Its SHA-256 in the summary identifies the input even when a previous step generated it. Keep the corresponding file for replay. The runner reads the batch and the summary includes aggregate results, router aliases and a link to the pinned calculator. Use aliases and batches suitable for the job's audience. Use the local command above for batches that must stay on your machine.

If another team wants to check the decision, pass them the run URL if they already have access, the input path and the accuracy floor. They can repeat the check on a batch they own using the same [versioned ZIP](https://github.com/loopdose/loopdose/archive/cdcb16d6d4afe1f81fc7dd533be8fba7d411629e.zip).

## Recheck or hand off the decision

To test the threshold, copy `sample.json`, change `contract.acceptance.min_acceptance_rate` from `0.75` to `0.90`, and pass your copy as the last argument to the command. Inspect `meets_minimum` for each router. To test a different review price, keep the 75% threshold and set A's `review` to `16000` micros. Its total becomes $0.036 and its cost per correct ticket becomes $0.012, so B is cheaper.

For the isolated Python command above, share the [source ZIP for the tested revision](https://github.com/loopdose/loopdose/archive/cdcb16d6d4afe1f81fc7dd533be8fba7d411629e.zip) and the [matching comparison script and sample](https://github.com/loopdose/loopdose/tree/cdcb16d6d4afe1f81fc7dd533be8fba7d411629e/examples/ticket-classification). Include your minimum accuracy and any cost you changed so the next team can reproduce the decision. For a different revision, open its GitHub file page and press **Y**, then copy the URL from the address bar. Keep support records on your own machine.
