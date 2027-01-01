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

## Review each new batch in a pull request

For a weekly or monthly audit, [copy this pull request workflow](review-routing.yml) to `.github/workflows/review-routing.yml` in your repository. It uses the same [pinned evaluator](#reuse-the-audit-from-github-actions) as the manual check. Your repository must allow GitHub Actions and this public reusable workflow. Review the files before enabling it. No schedule, installation or extra secrets are needed.

**Try two decisions in one internal pull request.** Start with fictional data. Keep the accuracy floor and costs fixed so that you can see exactly why the decision changes.

1. Add the workflow and copy [sample.json](sample.json) to `audits/current.json` on a branch in your repository. Set `contract.acceptance.min_acceptance_rate` to `0.90`. Commit both files, push the branch and open a pull request.
2. Open the PR’s **Checks** tab and follow the routing audit to its run summary. Run 1 (A) gets 3/4 and misses the floor. Run 2 (B) gets 4/4 and wins at $0.010 per correct ticket.
3. In the same PR, change only T3's `router-a` from `null` to `"access"` in the fictional batch. Commit and push. Both now get 4/4. A wins at $0.006 per correct ticket. Check that the summary shows a new batch SHA-256 and the same 90% floor. Keep the original result with its commit.

For later batches, replace `audits/current.json` with reviewed predictions and complete costs, then open a PR. GitHub evaluates the proposed merge on open, update or reopen when the PR diff includes that path. An unrelated commit on the same PR can rerun the same batch. Use the input hash to identify exact repeats. Formatting alone can change the hash. For each new decision, record what changed in the predictions, labels, rule or costs and which result your team reviewed. Fork PRs skip the audit job. Deleting the input leaves no batch to score.

Keep this [path-filtered check](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onpushpull_requestpull_request_targetpathspaths-ignore) optional. A skipped workflow can leave a required check pending. A successful job means scoring completed, even when no router meets the floor. Review the decision in the summary. Use small PRs and check that a run actually started. Bot-created PRs may require approval.

Use only data appropriate for everyone who can see your repository and its Actions summaries. For private records that must stay on your machine, use the [local comparison](#run-a-recurring-support-ticket-routing-audit-without-installing-loopdose). When a reviewer asks to repeat the check, send the [workflow example](review-routing.yml), the `Workflow used` revision and your floor. They can test the two changes above before switching to their own data. [Optional public feedback](https://github.com/loopdose/loopdose/issues/new?template=reuse.md) can confirm a first use, repeat or handoff without sharing inputs or run details.

## Reuse the audit from GitHub Actions

**Prefer to run on demand?** You can run the check in your own repository without write access to LoopDose.

1. Review the [complete manual workflow](https://raw.githubusercontent.com/loopdose/loopdose/3cb33f103bcd017c82482d10eab5ea1566537b27/examples/ticket-classification/audit.yml) and save it as `.github/workflows/audit.yml` on your default branch. Check that your repository allows Actions and calls to this public workflow. The example requests read access to contents and runs only on demand.
2. With write access to your repository, open **Actions → Audit ticket routing → Run workflow** on the default branch. Keep `public-example` for the first run. With GitHub CLI in your repository, the equivalent is `gh workflow run audit.yml -f batch=public-example`.
3. Open the run summary. At 75%, both routers qualify. A wins at $0.008 per correct ticket. To repeat with a different threshold, copy [sample.json](sample.json) to `audits/example.json`, set `contract.acceptance.min_acceptance_rate` to `0.90`, commit the file and enter `audits/example.json` instead of `public-example`. Only B qualifies at $0.010. Use fictional data in public repositories.

**Want to try the threshold before changing a repository?** [Open in Google Colab](https://colab.research.google.com/github/loopdose/loopdose/blob/main/examples/ticket-classification/audit.ipynb) or open the [versioned notebook](https://github.com/loopdose/loopdose/blob/3cb33f103bcd017c82482d10eab5ea1566537b27/examples/ticket-classification/audit.ipynb) in a Jupyter environment such as VS Code. Run both cells with 75 and then 90. The preview uses the four fixed results and prints the matching JSON for step 3. It does not launch a workflow or change the 75% shortcut.

**Already have a workflow?** For a batch committed in your repository, add this job under `jobs`. It runs on your event or schedule.

```yaml
routing_audit:
  permissions:
    contents: read
  uses: loopdose/loopdose/.github/workflows/ticket-routing-audit.yml@e69056fb7076f9d3bd752b315859169bbd1e2d73
  with:
    batch: public-example
```

**What will run in my repository?** Review the [pinned workflow](https://github.com/loopdose/loopdose/blob/e69056fb7076f9d3bd752b315859169bbd1e2d73/.github/workflows/ticket-routing-audit.yml) before enabling it. Both checkouts use the [same GitHub action](https://github.com/actions/checkout/blob/3d3c42e5aac5ba805825da76410c181273ba90b1/action.yml) with `persist-credentials: false`. One reads the [calculator and sample](https://github.com/loopdose/loopdose/tree/9a48a5d75056be65cc76732048d3701fe9675c83/examples/ticket-classification) and [Python SDK](https://github.com/loopdose/loopdose/tree/9a48a5d75056be65cc76732048d3701fe9675c83/python/src/loopdose) at a fixed commit. The other reads your repository at the event revision only when you supply a file. The job uses the runner's Python and needs no package install, LoopDose account or additional secrets. The runner image and its Python version can change.

For a reviewed batch in an existing workflow, replace `public-example` with a repository-relative path such as `audits/current.json` in the [sample format](sample.json).

**Cross-repository example.** [The receiving job](https://github.com/loopdose/benchmarks/actions/runs/53118566588/job/164488419765) in LoopDose's benchmarks repository verified a [different five-ticket batch](https://github.com/loopdose/benchmarks/blob/008cb1a9e3ef8bcbde4f4ffe174d185e404ac669/evaluation/ticket-routing/batch.json) at 90%. A was cheaper but missed the floor (4/5). B qualified (5/5, $0.012 per correct ticket). Both repositories belong to LoopDose.

Read the decision in the run summary. Numbered rows follow the order of the input's `runs`. A downstream job can read the JSON array in `needs.routing_audit.outputs.results`. The ranking uses the exact total divided by the number correct. The displayed per-ticket prices are truncated to whole USD micros. A missing cost on a qualifying run leaves the choice open.

The runner processes the batch in your GitHub job. The summary includes the batch SHA-256, accuracy floor, aggregate counts and costs. Keep the input with its owner. For a requested review, copy the `Workflow used` reference from the summary and include the decision rule. If the runner omits the revision, copy the SHA after `@` in the calling job's `uses:` line. Share a run link only with someone who already has access. They can repeat it with a batch of their own.

**For a reviewer who wants to repeat the check**, share the versioned job reference and the accuracy floor. A different floor can change the decision. For example, after running the public fixture:

> I checked the four fictional assignments at a 75% floor with [this workflow](https://github.com/loopdose/loopdose/blob/e69056fb7076f9d3bd752b315859169bbd1e2d73/.github/workflows/ticket-routing-audit.yml). Both routers qualified and A cost less per correct ticket. To reproduce it, [save the manual workflow](https://raw.githubusercontent.com/loopdose/loopdose/3cb33f103bcd017c82482d10eab5ea1566537b27/examples/ticket-classification/audit.yml) as `.github/workflows/audit.yml` and run it with `public-example`, or set `uses: loopdose/loopdose/.github/workflows/ticket-routing-audit.yml@e69056fb7076f9d3bd752b315859169bbd1e2d73` on the job and `batch: public-example` under `with`. For a new decision use your own reviewed queues, threshold and full batch costs.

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
