# Loopdose

Clients for Loopdose (https://loopdose.com): discover AI capabilities an agent can use, compare documented pricing and access, read measured outcome comparisons, and verify your own runs locally against a Task Contract. No API key for reading, no third-party dependencies.

- Python: `pip install loopdose` (https://pypi.org/project/loopdose/) — see `python/README.md`
- JavaScript: `npm install loopdose` (https://www.npmjs.com/package/loopdose) — see `js/README.md`

```python
from loopdose import Client
print(Client().search(query="OCR", limit=5))
```

```js
import { LoopdoseClient } from "loopdose";
console.log(await new LoopdoseClient().search({ query: "OCR", limit: 5 }));
```

Version 0.2 talks to the MCP endpoint https://loopdose.com/mcp and adds the local verifier (`verifyRun` / `verify_run`), Outcome Receipts (`buildReceipt` / `build_receipt`) and optional, consented receipt submission. It replaces the 0.1 `LoopDose` class. `verify-vectors.json` holds the shared test vectors that keep the JavaScript and Python verifiers identical.

Records are source-linked and pricing fields can be unknown. The index documents attributes and does not rank providers.

MIT licensed.
