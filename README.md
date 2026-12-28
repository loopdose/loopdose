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

## Loopdose Challenge: what does a correct result cost?

Reproduce the [20 synthetic invoice experiment](https://github.com/loopdose/benchmarks/tree/main/evaluation/invoices-pdf-v1) before measuring your own task. From a checkout of [loopdose/benchmarks](https://github.com/loopdose/benchmarks), with Python 3, Node 22+, Poppler and Tesseract English data installed:

```sh
python3 evaluation/invoices-pdf-v1/run.py --cycle "$(date +%F)"
```

The runner verifies the frozen fixtures against their checksums and compares three local routes using the same acceptance rule. Outputs are local and review-only; a repeated cycle reuses completed jobs. No account, provider key, paid service or upload is required. The small synthetic sample is not a prediction for your documents; compute and review costs are not measured.

Next, use the [same Agent Skill](skills/loopdose/SKILL.md) with your own acceptance rule and samples. Share a result or rule only voluntarily and with the separate consent described there.

## Portable Agent Plugin (Cursor / Grok Build)

This repository also packages the existing Agent Skill and read-only MCP as an [Agent Plugin 1.0.0](https://agent-plugins.org/). The plugin is free, MIT licensed, and does not need a Loopdose account or API key. The two manifests (`plugin.json`, `mcp.json`) use the existing `skills/loopdose` directory and connect only to `https://loopdose.com/mcp/read`. The plugin does not contain the hosted server's source code, install hooks, credentials, or payment tools.

**Test locally before using or submitting to a marketplace:** from a checked-out copy of this repository, copy `plugin.json`, `mcp.json`, `LICENSE`, `README.md`, and the `skills/` directory into a new local plugin folder `~/.cursor/plugins/local/loopdose` (do not overwrite an existing plugin). Reload the client, open Customize, and confirm the Loopdose Skill and remote MCP are both shown. Enable the remote MCP only if you want to send non-sensitive task queries. With the client connected, ask it to call `choose_tool` for "extract invoice totals" using fictional requirements; inspect the returned verdict, next step and evidence limits. The Skill's local demo uses the Python SDK and fictional data: run `python3 scripts/measure.py --demo` from the Skill folder with the SDK installed. Do not send demo receipts or enable usage statistics for QA. A marketplace listing is separate from this local installation.

Read-only queries send the requested inputs to the remote service; use the local SDK for confidential data. Optional Skill sharing and usage statistics are separate opt-ins, not prerequisites, and the Skill does not make paid provider calls. See [privacy policy](https://loopdose.com/v2/legal#privacy), [terms of use](https://loopdose.com/v2/legal#terms), and [support](mailto:hola@loopdose.com).

Records are source-linked and pricing fields can be unknown. The index documents attributes and does not rank providers.

MIT licensed.
