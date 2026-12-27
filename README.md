# Loopdose

Clients for Loopdose (https://loopdose.com): discover AI capabilities an agent can use, compare documented pricing and access, read measured outcome comparisons, and verify your own runs locally against a Task Contract. No API key for reading, no third-party dependencies.

- Python: `pip install loopdose` (https://pypi.org/project/loopdose/) — see `python/README.md`
- JavaScript: `npm install loopdose` (https://www.npmjs.com/package/loopdose) — see `js/README.md`

Start with `choose_tool`: give the task and your limits, get up to three measured options with cost per correct result, whether each fits, a portable Task Contract, a snapshot to keep and the next step. No account.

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

**Agent Skill:** [`skills/loopdose`](skills/loopdose/SKILL.md) measures the cost per accepted result of your own batch on your machine, without an account, and its tests run here against the SDK.

To install the Skill for an agent in a project you actually use, review the [Skill instructions](skills/loopdose/SKILL.md) first, then run:

```sh
npx skills add loopdose/loopdose --skill loopdose
```

Choose only the agent(s) you want to use. The Skill uses the published Python SDK for local measurement; no Loopdose account or provider keys are required for the local demo. The `skills` CLI offers optional installation telemetry; to opt out, prefix the command with `DISABLE_TELEMETRY=1`. For the local recipe and consent controls, see the [Skill instructions](skills/loopdose/SKILL.md).

Records are source-linked and pricing fields can be unknown. The index documents attributes and does not rank providers.

MIT licensed.
