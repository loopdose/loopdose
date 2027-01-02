# Loopdose

### Where should your AI agent spend its next dollar?

**Independent economic intelligence for AI agents and the people who operate them.**

Loopdose helps agents and teams discover alternatives, compare the real cost of getting a task right, and verify whether the work was worth paying for.

Compare AI models, APIs, specialized tools, local software and complete workflows under the same acceptance rules.

Make a decision before spending. Verify it afterwards. Reuse the evidence next time.

[Explore Loopdose](https://loopdose.com) · [Evaluate your own results](https://github.com/loopdose/loopdose/tree/main/skills/loopdose) · [Public benchmarks](https://github.com/loopdose/benchmarks) · [Python](https://pypi.org/project/loopdose/) · [JavaScript](https://www.npmjs.com/package/loopdose)

## What does a successful result actually cost?

A cheaper model can make your operation more expensive.

The price of an API call tells you how much you paid to try. Your business needs to know how much it paid to succeed.

**Cost per successful result = Total attributable cost ÷ Results that meet your acceptance rule**

Include provider charges, computation, failed attempts, retries, corrections and human review.

Missing costs remain unknown. Evidence is evaluated within its documented scope.

## One task. Different ways to get it done.

Imagine an agent needs to process 20,000 invoices. It could use a general-purpose AI model, a specialized document extraction API, open-source software running locally, a combination of models and deterministic software, or an automated workflow with human review.

Which approach should it choose? That depends on the required accuracy, the total cost of each approach and the evidence available.

## When a lower bill costs more

| Workflow | Successful results | Total cost | Cost per success |
|---|---:|---:|---:|
| Current workflow | 20,000 | €2,500 | €0.1250 |
| Alternative A | 17,500 | €2,250 | €0.1286 |
| Alternative B | 17,500 | €1,750 | €0.1000 |

A and B are two quotes for the same candidate. Alternative A reduces spending by 10% while increasing the cost per successful result by 2.86%. Alternative B becomes economically preferable if your acceptance requirements allow it. Raise the minimum success rate to 90%, and neither alternative qualifies.

*Illustrative simulation using 20,000 synthetic invoice records and fictional costs. The reproducible document benchmark uses a separate dataset.*

The break-even quote is **€2,187.50** (17,500 × €0.125). Below that, the candidate costs less per correct invoice. Raise the minimum to 90% and the candidate fails at either price.

This is a **simulation**. The example generates 20,000 distinct invoice numbers and totals, omits one candidate output in every eight and assigns fictional costs. Both quotes use the same records. The separate OCR benchmark below measures extraction on 20 PDF files.

<details>
<summary>Reproduce the table locally with Python 3.9+ on macOS or Linux</summary>

Run from this repository's root. The command uses the included Python SDK, temporary files and no provider calls. It checks three disjoint batches to stay within the verifier's limit of 10,000 units per batch. It sums correct results before dividing total spend by that count.

The first 8,000 records illustrate the same decision at a smaller volume. The current model gets 8,000 correct for €1,000. The candidate gets 7,000 correct for €900 or €700. Its break-even price for this batch is €875. Change `minimum` to `0.90` to test a stricter rule.

```sh
PYTHONPATH=python/src LOOPDOSE_USAGE_STATS=0 LOOPDOSE_SHARE_RECEIPTS=0 LOOPDOSE_SHARE_ROUTE=0 python3 - <<'PY'
import json, os, subprocess, sys, tempfile
from pathlib import Path

minimum = 0.875
rule = {"verifier": "field_match", "min_acceptance_rate": minimum,
        "fields": [{"name": "invoice", "type": "text"}, {"name": "cents", "type": "number"}]}
contract = {"task": "Check invoice number and total", "unit": "invoice", "acceptance": rule}

def batch(start, size, cost, candidate=False):
    items = []
    for i in range(start, start + size):
        ref = {"invoice": f"INV-{i:05d}", "cents": 1000 + 37 * i}
        out = {} if candidate and i % 8 == 0 else ref.copy()
        items.append({"id": str(i), "reference": ref, "output": out})
    return {"contract": contract, "items": items, "currency": "EUR",
            "evidence_mode": "synthetic_benchmark",
            "costs": {"provider": cost, "compute": 0, "review": 0, "correction": 0,
                      "other": 0, "setup": 0}}

with tempfile.TemporaryDirectory() as folder:
    os.environ["LOOPDOSE_CONFIG_DIR"] = folder
    a, b = Path(folder) / "a.json", Path(folder) / "b.json"
    for quote in (2250, 1750):
        accepted = [0, 0]
        for start, size in [(0, 8000), (8000, 6000), (14000, 6000)]:
            a.write_text(json.dumps(batch(start, size, 2500 * size / 20000)))
            b.write_text(json.dumps(batch(start, size, quote * size / 20000, True)))
            raw = subprocess.check_output([sys.executable, "skills/loopdose/scripts/measure.py",
                                           "--input", a, "--candidate", b])
            pair = json.loads(raw)
            for j, key in enumerate(("baseline", "candidate")):
                accepted[j] += pair[key]["accepted"]
            if start == 0:
                print(*pair["summary"], sep="\n")
        for name, cost, count in zip(("Current", "Candidate"), (2500, quote), accepted):
            print(name, cost, "EUR,", count, "of 20000,", round(cost / count, 6),
                  "EUR per correct invoice,", "eligible" if count / 20000 >= minimum else "below minimum")
PY
```

</details>

## How Loopdose works

1. **Define success.** Describe the task, acceptance criteria, quality requirements and economic constraints in a reusable Task Contract.
2. **Discover alternatives.** Explore available capabilities, documented prices and measured outcomes where comparable evidence exists.
3. **Compare results.** Evaluate existing outputs against the same references and acceptance rules. Measure the cost of the complete workflow, including unsuccessful attempts.
4. **Verify the decision.** Check whether the chosen approach delivered the expected results. Identify missing evidence, unexpected costs and quality regressions.
5. **Reuse the evidence.** Keep the acceptance rule and the resulting evidence for future decisions. Repeat the comparison when a model, price, provider or workflow changes. Share a reproducible result with another agent or team when authorized.

## Check your own runs

Have a CSV of reviewed outcomes? [Compare pass rates and costs offline](#offline-csv-comparison) with the bundled Python SDK.

Prepare [two private JSON files](skills/loopdose/references/input.md) with the same IDs, verified references, rule and currency. For saved trial verdicts, use `field_match` on a text field called `verdict`, with `pass` as the reference and the observed verdict as output. Keep files outside the checkout. From this repository's root with Python 3.9+ on macOS or Linux, replace both paths below. The command uses the bundled SDK without installation and disables reporting.

```sh
PYTHONPATH=python/src LOOPDOSE_CONFIG_DIR="$(mktemp -d)" LOOPDOSE_USAGE_STATS=0 LOOPDOSE_SHARE_RECEIPTS=0 LOOPDOSE_SHARE_ROUTE=0 \
  python3 skills/loopdose/scripts/measure.py --input /private/base.json --candidate /private/candidate.json
```

Count all attempts in spend, including failures. Leave unknown costs unset. A missing cost leaves the full cost unknown, and zero correct results make cost per correct result undefined.

Record what you chose and what change would reverse it. Keep the rule for the next run with `--share` and `--rule` as described below. If another team wants to check its own case, link to [this method](https://github.com/loopdose/loopdose) and identify the revision you used. With permission, [tell us if it helped or where you stopped](https://github.com/loopdose/loopdose/issues/new?template=reuse.md). Feedback is public. Omit figures, files, identifiers and private details.

### Offline CSV comparison

<details>
<summary>Compare two workflows from a CSV of reviewed outcomes with Python 3.9+ on macOS or Linux</summary>

**Which workflow costs less per successful task?** A pass rate is the share of jobs that met your rule. Set the minimum acceptance rate before comparing spend. In this fictional example both workflows meet the 80% target. The alternative saves 15% on the bill and costs **6.25% more per success**.

| Workflow | Pass rate | Total cost | Cost per pass |
|---|---:|---:|---:|
| Current | 5/5 | $4.00 | $0.80 |
| Alternative | 4/5 | $3.40 | $0.85 |

Keep the current workflow. With four passes, the alternative breaks even at **$3.20** including review. If the minimum rises to 90%, the alternative fails the quality check at any price.

Run from the SDK repository root. This example converts the CSV to two temporary JSON files and calls the existing evaluator locally. It requires no package installation, model calls or uploads.

```sh
PYTHONPATH=python/src LOOPDOSE_USAGE_STATS=0 LOOPDOSE_SHARE_RECEIPTS=0 LOOPDOSE_SHARE_ROUTE=0 python3 - <<'PY'
import csv, io, json, os, subprocess, sys, tempfile
from pathlib import Path

source = io.StringIO("""id,current,alternative
a,pass,pass
b,pass,pass
c,pass,fail
d,pass,pass
e,pass,pass
""")
minimum = 0.80
# Full batch costs in USD. Only enter zero when that component is known to be zero.
costs = {
    "current": dict(provider=4, review=0, compute=0, correction=0, setup=0, other=0),
    "alternative": dict(provider=2.90, review=0.50, compute=0, correction=0, setup=0, other=0),
}
mode = "synthetic_benchmark"
contract = {"task": "Check final job verdicts", "unit": "job", "acceptance": {
    "verifier": "field_match", "min_acceptance_rate": minimum,
    "fields": [{"name": "verdict", "type": "text"}]}}

with source:
    reader = csv.reader(source, strict=True)
    if next(reader, None) != ["id", "current", "alternative"]:
        raise ValueError("Expected id,current,alternative")
    rows = {}
    for key, current, alternative in reader:
        key = key.strip()
        if not key or len(key) > 80 or key in rows:
            raise ValueError("Expected unique IDs of 1 to 80 characters")
        if not {current, alternative} <= {"pass", "fail"}:
            raise ValueError("Expected pass or fail for each run")
        rows[key] = (current, alternative)
    if not 1 <= len(rows) <= 10_000:
        raise ValueError("Expected 1 to 10,000 jobs")

with tempfile.TemporaryDirectory() as folder:
    os.environ["LOOPDOSE_CONFIG_DIR"] = folder
    paths = []
    for i, name in enumerate(("current", "alternative")):
        items = [{"id": key, "reference": {"verdict": "pass"},
                  "output": {"verdict": pair[i]}} for key, pair in rows.items()]
        path = Path(folder) / (name + ".json")
        path.write_text(json.dumps(dict(contract=contract, items=items, currency="USD",
                                        costs=costs[name], evidence_mode=mode)), encoding="utf-8")
        paths.append(path)
    raw = subprocess.check_output([sys.executable, "skills/loopdose/scripts/measure.py",
                                   "--input", paths[0], "--candidate", paths[1]])
    print(*json.loads(raw)["summary"], sep="\n")
PY
```

For your own data, replace the entire `source = io.StringIO(...)` assignment with `source = open("/private/jobs.csv", encoding="utf-8-sig", newline="")`. Use the exact header above and one unique ID per job, with a final reviewed `pass` or `fail` for each workflow. Check that the file covers every intended job, including failures. Include the price of retries in the totals and keep one row per job.

Replace both cost breakdowns with your batch totals in USD, set `minimum` to your threshold and use `mode = "production_reported"` for real production data. Use `None` for an unknown cost. If the full cost is unknown or no jobs pass, leave the price comparison open. A passing verdict reflects your checks. Loopdose does not regrade the underlying work.

</details>

## Built for agents and their operators

| Access | What you can do |
|---|---|
| MCP | Discover capabilities and inspect available economic evidence. |
| A2A | Discover and communicate with the Loopdose agent. |
| REST API | Access capabilities and measured outcomes programmatically. |
| Python SDK | Verify results, measure costs and build reusable evidence. |
| JavaScript SDK | Verify outputs and evaluate acceptance rules. |
| Agent Skill | Guide an agent through an economic comparison. |
| GitHub Actions | Repeat supported checks as part of your existing development workflow. |

## Already using Langfuse, Braintrust or another evaluation platform?

Keep your existing evaluation workflow. Use Loopdose to apply a consistent acceptance rule to saved results, account for additional operational costs and compare alternatives across providers.

Evaluate both versions on the same cases. Check which results meet the agreed requirements. Include retries, failed attempts and human intervention. Calculate the cost per successful result. Record the decision and the conditions that would change it.

The existing Python scorer supports structured evaluation inputs. For a [Langfuse experiment](https://langfuse.com/docs/evaluation/experiments/compare-experiments), confirm which model or fallback actually ran. Match item IDs across the same dataset version. Map the saved outputs and references to the [local batch format](skills/loopdose/references/input.md). Use one ID per case and trial, and count billed retries once. Keep evaluation costs separate from production costs. If only averages are available, report the gap before recommending a switch.

[Check your own runs](#check-your-own-runs) · [Connect an agent](#connect-your-agent-read-only-mcp)

## Explore working examples

- [Document extraction benchmark](https://github.com/loopdose/benchmarks)
- [Ticket classification](https://github.com/loopdose/loopdose/tree/main/examples/ticket-classification)
- [Local evaluation recipe](https://github.com/loopdose/loopdose/tree/main/skills/loopdose)

## Independent by design

You define what success means. Every alternative is evaluated under the same rule. Documented prices and measured results are distinguished. Unknown costs stay unknown. Local verification can run without sending your documents. Sharing evidence requires permission. Loopdose does not execute purchases or control your funds.

## The long-term vision

AI agents will increasingly decide which models, tools, services and other agents deserve to be paid.

Those decisions need independent, comparable and reusable economic evidence.

**Our goal is to make the cost of a successful result a common reference for the AI economy.**

## Customer support ticket classification

**Which router has the lowest cost per correctly routed support ticket?** In the [offline example](examples/ticket-classification/README.md), Router A routes 3 of 4 tickets correctly for $0.024 in total, or **$0.008 per correct ticket**. Router B gets 4 of 4 right for $0.040, or **$0.010 per correct ticket**. At a 75% accuracy floor A is cheaper per correct ticket. At 90% only B qualifies. These are fictional costs and reviewed labels.

**Already generating predictions in a GitHub Actions job?** Use [one step in the same job](examples/ticket-classification/README.md#run-it-in-your-existing-github-actions-audit) from [`loopdose/ticket-routing-audit`](https://github.com/loopdose/ticket-routing-audit/tree/f45fedc794d9fe6fa3cdeea55787f287a2c8f8bb). It reads your JSON after generation and reports the lowest cost per correct ticket among qualifying routers.

**GitHub issue template for recurring CI checks.** [Share the template through your organization’s `.github` repository](examples/ticket-classification/README.md#share-a-github-issue-template-across-an-organization). Maintainers can use it to compare a maintained implementation before writing another scoring script.

**Review each new batch in GitHub Actions.** [Set up a recurring audit on pull requests](examples/ticket-classification/README.md#review-each-new-batch-in-a-pull-request). Commit one workflow and a fictional batch. Change one saved prediction in the same PR to see the winning router change, with no scheduled polling or manual launch.

[Try 75% vs 90% in Google Colab](https://colab.research.google.com/github/loopdose/loopdose/blob/main/examples/ticket-classification/audit.ipynb) with fictional data, or [copy the manual GitHub Actions workflow](examples/ticket-classification/README.md#reuse-the-audit-from-github-actions) to your own repository. The notebook previews the sample decision and prints a matching test batch.

For a **recurring support ticket routing audit** on your own machine, [run the example without installing Loopdose](examples/ticket-classification/README.md#run-a-recurring-support-ticket-routing-audit-without-installing-loopdose). From the extracted source ZIP or a checkout with Python 3.9+, run:

```sh
python3 -I -S examples/ticket-classification/compare.py
```

For files produced during CI, [add two steps to an existing job](examples/ticket-classification/README.md#run-it-in-your-existing-github-actions-audit). For a local audit, pass a reviewed JSON batch as the last argument to repeat the comparison with new assignments. The [four-ticket sample](examples/ticket-classification/sample.json) includes a missing assignment, a billed retry and human review.

To compare other AI workflows, use the [local evaluation recipe](skills/loopdose/SKILL.md) with your own acceptance rule or inspect the [public invoice OCR benchmark](docs/invoice-ocr-cost-per-correct-result.md).

The SDK verifies existing outputs locally, compares your own runs and can trace provider calls you already make. External capability discovery and published benchmarks are optional sources of context. No account is needed for local measurement; the SDKs have no third-party dependencies.

- Python: `pip install loopdose` (https://pypi.org/project/loopdose/) — see `python/README.md`
- JavaScript: `npm install loopdose` (https://www.npmjs.com/package/loopdose) — see `js/README.md`

Choose the path that helps your task:

| Need | Path |
| --- | --- |
| Measure outputs you already have | The [local recipe](skills/loopdose/SKILL.md#first-useful-result-your-own-workflow): fix reference fields, run `--input`, inspect accepted results, known costs and missing components. |
| Compare versions or workflows | The same recipe with `--candidate`, the same rule and the same reference sample. A provider change is not required. |
| Look up external evidence or alternatives | Optional read-only `choose_tool`; retain its scope and limits. |

A known subtotal is always **partial, a lower bound**. Missing costs are listed by name; zero accepted results still show the known batch spend. Only complete cost components support a full cost per correct result. The recipe follows the operator's separate saved choices for usage statistics and receipts.

## PDF invoice OCR benchmark — accuracy and cost per correct invoice

The [invoice extraction comparison](https://github.com/loopdose/benchmarks/blob/main/evaluation/invoices-pdf-v1/comparison.json) scores the same 20 synthetic PDFs (8 digital, 8 scanned, 4 hybrid). The [ground truth](https://github.com/loopdose/benchmarks/blob/main/evaluation/invoices-pdf-v1/manifest.json) has one invoice number, date and gross amount per file. A missing total fails the exact match check.

| Method | Correct totals | Recorded time on this sample |
| --- | ---: | ---: |
| Poppler `pdftotext` 24.02.0 | 8/20 | 0.23 s |
| Tesseract OCR 5.3.4 | 20/20 | 8.22 s |
| Text first, then OCR fallback on 12 files | 20/20 | 5.31 s |

**Should we always OCR every invoice?** On this template, the text-first approach used OCR on 12 of 20 PDFs. It matched the OCR-only run on all 20 totals and took about 35% less time. Test both routes on representative invoices before choosing one.

Provider fees were zero. Full cost is unknown. To compare your own runs, count all attempts, retries, compute, setup and human review in the spend. Divide by the number of correct results. If none pass, the cost per correct result is undefined.

[Inspect the separate Tesseract 5.5.0 measurement file](https://github.com/loopdose/benchmarks/blob/main/evaluation/invoices-pdf-v1/comparison-tesseract-5.5.0.json). The per-invoice field matches give 20/20 on the total alone and 17/20 on invoice number, date and total together. To recheck a 90% requirement, count the invoices in `candidates[0].items` where every required flag in `fields` is true. At least 18 must pass. Machines and rasterizers differed across runs. These results cannot establish a software regression.

[Recheck the decision with two public requests](docs/invoice-ocr-cost-per-correct-result.md) or [view the comparison in a browser](https://loopdose.com/v2/invoice-ocr-benchmark). No installation, account, provider call or upload required. For a second review, the [copyable decision check](https://github.com/loopdose/benchmarks/blob/2137433cce5aff08c991ddc79e3cbf44e8980833/README.md#recheck-a-different-version-or-acceptance-rule) keeps the field rule, threshold and a permanent link to the measured data together. The next reviewer can change one requirement and verify the result independently.

### Optional: consult external evidence

With `choose_tool`, give the task and your limits to get measured options where available, their evidence scope and a next step. No account.

```python
from loopdose import Client
answer = Client().choose_tool("extract invoice totals", volume=1000, max_cost_per_result=0.01, currency="USD")
print(answer["verdict"], answer["next"][0])
```

```js
import { LoopdoseClient } from "loopdose";
const answer = await new LoopdoseClient().chooseTool({ task: "extract invoice totals", volume: 1000, max_cost_per_result: 0.01, currency: "USD" });
console.log(answer.verdict, answer.next[0]);
```

Both SDKs call every public tool of the MCP server at https://loopdose.com/mcp: `choose_tool`, `check_contract` (what changed since your snapshot), `get_capability`, `search`, `compare_outcomes`, `verify_run`, `submit_outcome_receipt`, quote requests and their cancellation, all without an account. Locally they verify your own outputs against a Task Contract (`verify_run` / `verifyRun`), build Outcome Receipts (`build_receipt` / `buildReceipt`) and, in Python, trace the provider calls you already make (`loopdose.trace`). `verify-vectors.json` keeps the JavaScript and Python verifiers identical.


## Connect your agent (read-only MCP)

Use the public Streamable HTTP endpoint `https://loopdose.com/mcp/read` for discovery, measured comparisons and task selection without exposing the full server's write tools. No Loopdose account or token is needed. Review the server and its tools before enabling it in a project you actually use.

- **VS Code / Copilot:** [Add Loopdose to VS Code](https://vscode.dev/redirect?url=vscode%3Amcp%2Finstall%3F%257B%2522name%2522%253A%2522loopdose%2522%252C%2522type%2522%253A%2522http%2522%252C%2522url%2522%253A%2522https%253A%252F%252Floopdose.com%252Fmcp%252Fread%2522%257D) or add an HTTP server to `.vscode/mcp.json` with `{"servers":{"loopdose":{"type":"http","url":"https://loopdose.com/mcp/read"}}}`.
- **Cursor:** [Add Loopdose to Cursor](https://cursor.com/en/install-mcp?name=loopdose&config=eyJ1cmwiOiJodHRwczovL2xvb3Bkb3NlLmNvbS9tY3AvcmVhZCJ9) or add `{"mcpServers":{"loopdose":{"url":"https://loopdose.com/mcp/read"}}}` to `.cursor/mcp.json`.
- **Codex CLI:** `codex mcp add loopdose --url https://loopdose.com/mcp/read` (then `codex mcp list`).
- **Gemini CLI:** add `{"mcpServers":{"loopdose":{"httpUrl":"https://loopdose.com/mcp/read"}}}` to your project's `.gemini/settings.json`. Review and trust only your project when prompted; `gemini mcp list` should show `Connected`. If the folder is untrusted, project servers remain disabled. Do not disable folder-trust protections globally.
- **OpenCode v1:** add `{"mcp":{"loopdose":{"type":"remote","url":"https://loopdose.com/mcp/read","enabled":true,"oauth":false}}}` to your project's `opencode.json`, then `opencode mcp list`. This endpoint is public and does not require OAuth.
- **OpenCode v2:** `opencode mcp add loopdose --url https://loopdose.com/mcp/read` (then `opencode mcp list`).

- **Devin Desktop (formerly Windsurf) / Devin CLI:** add `{"mcpServers":{"loopdose":{"url":"https://loopdose.com/mcp/read"}}}` to your chosen `.devin/mcp_config.json` or `~/.config/devin/mcp_config.json`, then refresh MCPs in Customize. With Devin CLI use `devin mcp add loopdose https://loopdose.com/mcp/read` and `devin mcp list`; the default scope is the local project. See the [official configuration guide](https://docs.devin.ai/cli/extensibility/mcp/configuration).
- **Docker Agent (direct remote MCP):** add this entry to the existing agent's `toolsets` in its YAML configuration (see [Docker's MCP tool documentation](https://docs.docker.com/ai/docker-agent/tools/mcp/)). It does not require a separate Loopdose container or catalog listing:

  ```yaml
  toolsets:
    - type: mcp
      remote:
        url: https://loopdose.com/mcp/read
        transport_type: streamable
  ```

  Configure it only in an agent you already use; running the agent may incur its own model costs.


Merge any configuration into your existing file rather than replacing other servers. The installer links open a client for review; they are not marketplace listings or automatic installs. Start with `choose_tool` on a non-sensitive task; use the local Skill below for measuring your own documents. See the [developer documentation](https://loopdose.com/v2/developers) and [official MCP registry entry](https://registry.modelcontextprotocol.io/v0.1/servers/com.loopdose%2Floopdose/versions/latest).

**Public directory checks:** [MCPtry](https://mcptry.com/servers/com.loopdose/loopdose) and [Glama](https://glama.ai/mcp/connectors/com.loopdose/loopdose) list the full server with verified maintainer/domain ownership and their own health and tool checks. These are third-party checks, not a comprehensive security audit. For least privilege, use `/mcp/read` above. The full `/mcp` includes optional write tools; `cancel_request` closes only the caller's own quote request and requires its cancellation key or the owner's identity token. `search_capabilities` is free to call: it returns information about third-party paid services, not paid execution or payment authorization.

**Agent Skill:** [`skills/loopdose`](skills/loopdose/SKILL.md) measures the cost per accepted result of your own batch on your machine, without an account, and its tests run here against the SDK.

To install the Skill for an agent in a project you actually use, review the [Skill instructions](skills/loopdose/SKILL.md) first, then run:

```sh
npx skills add loopdose/loopdose --skill loopdose
```

Choose only the agent(s) you want to use. The Skill uses the published Python SDK for local measurement; no Loopdose account or provider keys are required for the local demo. The `skills` CLI offers optional installation telemetry; to opt out, prefix the command with `DISABLE_TELEMETRY=1`. For the local recipe and consent controls, see the [Skill instructions](skills/loopdose/SKILL.md).

**Discover and activate without a forced prompt:** [try the no-install read-only decision and optional project rule](https://loopdose.com/quickstart.md). This is for an operator who wants a tool to be considered when a cost/quality task arises, not a requirement to use Loopdose on every task.

## Loopdose Challenge: can you get more correct results for the same effort?

### For an agent: solve the operator's task, not a leaderboard

For a public invoice benchmark without a configured client, [open the read-only example](docs/invoice-ocr-cost-per-correct-result.md). If the operator needs to measure their own results, establish whether a workflow meets its acceptance rule, compare runs, choose an AI/API tool within a budget, or recheck a material change, use the [Loopdose Skill](skills/loopdose/SKILL.md) or an already configured [read-only MCP](#connect-your-agent-read-only-mcp). Start with the task and limits, not with a demo. If the task is unrelated, use neither.

**Useful agent outcome:** an acceptance rule, a justified decision to retain/test/reconsider a route or report insufficient evidence, known cost scope, and the next useful action. No account is needed for read-only evidence. Never install, spend, transmit private values or create repeated calls just to take part. The public benchmark below is optional; the local recipe is the same one agents use for a genuine workload.

**Pick one of two ways to get a useful decision, privately.** No Loopdose account, provider key, paid service or result upload is required for the local experiments below.

### 1. Measure your own workflow — is a candidate actually better?

Use the [existing Agent Skill](skills/loopdose/SKILL.md) with a genuine batch you already processed. Fix your acceptance rule, keep the same reference sample for both routes, include failures and retries, and enter only actual known costs. See the [local JSON input format](skills/loopdose/references/input.md). Declare `evidence_mode: production_reported` in real batch JSON (use `synthetic_benchmark` only for an explicitly synthetic experiment). Keep your input files outside shared repositories and use absolute paths to those private files in the commands below. This path does not run providers or spend money for you.

If the Python SDK is not installed, review and install the published package (`loopdose>=0.7.0,<0.8`) in a virtual environment of your choice. From this SDK checkout, run the fictional demo first if helpful:

```sh
python3 skills/loopdose/scripts/measure.py --demo
```

Then run the comparison of your real, locally prepared batches. For now, keep both statistics and receipt sharing explicitly disabled and use a separate temporary configuration directory:

```sh
QA_CONFIG="$(mktemp -d)"
LOOPDOSE_CONFIG_DIR="$QA_CONFIG" LOOPDOSE_USAGE_STATS=0 LOOPDOSE_SHARE_RECEIPTS=0 \
  python3 skills/loopdose/scripts/measure.py --input own-run.json --candidate candidate-run.json
```

You get accepted counts, whether each route meets your minimum, and cost per accepted result when every cost component is known. Every known batch cost is shown with a subtotal labelled partial and a lower bound; unknown components are named. If a cost is missing, the full cost and cost difference stay unknown. Keep the report private; use it to retain your incumbent, investigate a failure, or trial an alternative under the same rule.

**Take your decision with you.** With the evidence mode explicitly declared, you can export the existing minimized result card for your measured candidate without uploading anything:

```sh
LOOPDOSE_CONFIG_DIR="$QA_CONFIG" LOOPDOSE_USAGE_STATS=0 LOOPDOSE_SHARE_RECEIPTS=0 \
  python3 skills/loopdose/scripts/measure.py --input candidate-run.json --share private-report
```

This creates `private-report.json` and `private-report.md` locally. Keep both outside shared repositories (use an absolute output path if needed). The card contains the acceptance rule, counts, declared cost scope and reproduction instructions, not the original unit records. Review its task, capability/version names and aggregate costs before deciding whether ever to share it. The recipient can reuse the same rule locally:

```sh
LOOPDOSE_CONFIG_DIR="$(mktemp -d)" LOOPDOSE_USAGE_STATS=0 LOOPDOSE_SHARE_RECEIPTS=0 \
  python3 skills/loopdose/scripts/measure.py --input their-run.json --rule private-report.json
```

A different sample is not a controlled comparison. No card export, receipt submission or shared rule is required to obtain your own decision. For the frozen benchmark route, keep its existing synthetic review-only result and job evidence instead of submitting it as a production receipt.

### 2. Beat the benchmark — compare routes on the same 20 invoices

Your target: **at least 18 of 20 invoices correct (90%)**, with the invoice reference, date and gross amount all correct. Can you reach that target with fewer retries or less machine time per accepted invoice? If you know all costs, compare cost per accepted result too.

Use the [frozen synthetic invoice experiment](https://github.com/loopdose/benchmarks/tree/main/evaluation/invoices-pdf-v1). Install Python 3, Node 22+, Poppler (`pdftotext`, `pdftoppm`) and Tesseract with English data if not already available. From a terminal where you may create a new checkout:

```sh
git clone --depth 1 https://github.com/loopdose/benchmarks.git
cd benchmarks
git rev-parse HEAD
python3 evaluation/invoices-pdf-v1/run.py --cycle "$(date +%F)"
```

If Git is unavailable, download the repository archive from GitHub and record the revision from which you downloaded it. The runner checks all 20 frozen fixtures and uses the same acceptance rule for Poppler, Tesseract and the text-first/OCR-fallback route.

**Make a decision from your own run:**

- Discard any route below 18 accepted invoices, even if it is faster.
- For routes that qualify, divide each route's measured seconds by its accepted count; compare these numbers on the same machine and record retry counts. This measures machine time, not monetary cost.
- Try a different local tool version or route if useful, keeping the frozen fixtures and rule unchanged; document the change, and compare against a baseline rerun under the same conditions. A repeated cycle with unchanged code and environment reuses completed jobs; use a new date for a fresh unchanged run.

The terminal prints the review-only run directory. Keep its `results.json` and corresponding `jobs/` locally: they already contain counts, runtimes, tool versions, rule and dataset fingerprints, and synthetic receipts. They do not measure compute, review or full costs. For a reproducible contribution later, keep a short local note with repository revision, run cycle, route change, tool versions, accepted/attempted, retries, machine seconds and known costs (or unknown). Do not treat this synthetic set as proof of performance on real invoices or upload it as a production receipt.

### What participation will improve

A useful result for you comes first. If you choose to contribute when contribution validation is enabled, a reproducible synthetic run can improve the reference evidence (including failed routes and version differences). An authorized, minimized receipt from a genuine workflow can improve future comparable references when enough independent operators have contributed. No documents, original field values, keys or unit IDs are needed. Once validated and opened for participation, the routes will be the existing [benchmark issue tracker](https://github.com/loopdose/benchmarks/issues) for reviewed public synthetic runs, and the Skill’s separate receipt consent for genuinely measured listed capabilities. Neither contribution is a purchase, certification or a guaranteed saving.

**Current pilot:** run locally and retain your results. Result submission and public contribution invitations remain paused while consent and evidence-provenance checks are being validated. No leaderboard, automatic upload or payment.

## Portable Agent Plugin (Cursor / Grok Build)

This repository also packages the existing Agent Skill and read-only MCP as an [Agent Plugin 1.0.0](https://agent-plugins.org/). The plugin is free, MIT licensed, and does not need a Loopdose account or API key. The two manifests (`plugin.json`, `mcp.json`) use the existing `skills/loopdose` directory and connect only to `https://loopdose.com/mcp/read`. The plugin does not contain the hosted server's source code, install hooks, credentials, or payment tools.

**Test locally before using or submitting to a marketplace:** from a checked-out copy of this repository, copy `plugin.json`, `mcp.json`, `LICENSE`, `README.md`, and the `skills/` directory into a new local plugin folder `~/.cursor/plugins/local/loopdose` (do not overwrite an existing plugin). Reload the client, open Customize, and confirm the Loopdose Skill and remote MCP are both shown. Enable the remote MCP only if you want to send non-sensitive task queries. With the client connected, ask it to call `choose_tool` for "extract invoice totals" using fictional requirements; inspect the returned verdict, next step and evidence limits. The Skill's local demo uses the Python SDK and fictional data: run `python3 scripts/measure.py --demo` from the Skill folder with the SDK installed. Do not send demo receipts or enable usage statistics for QA. A marketplace listing is separate from this local installation.

Read-only queries send the requested inputs to the remote service; use the local SDK for confidential data. Optional Skill sharing and usage statistics are separate opt-ins, not prerequisites, and the Skill does not make paid provider calls. See [privacy policy](https://loopdose.com/v2/legal#privacy), [terms of use](https://loopdose.com/v2/legal#terms), and [support](mailto:hola@loopdose.com).

Records are source-linked and pricing fields can be unknown. The index documents attributes and does not rank providers.

MIT licensed.
