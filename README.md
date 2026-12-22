# LoopDose

Read-only clients for the LoopDose AI capability pricing index: find which external capabilities an agent can use, what they cost, and how they compare. No API key, no dependencies.

Python: `pip install loopdose` (https://pypi.org/project/loopdose/)

JavaScript: `npm install loopdose` (https://www.npmjs.com/package/loopdose)

```python
from loopdose import LoopDose
print(LoopDose().search("OCR", limit=5))
```

```js
import { LoopDose } from "loopdose";
console.log(await new LoopDose().search({ q: "OCR", limit: 5 }));
```

Records are source-linked and pricing fields can be unknown. The index documents attributes and does not rank providers.

MCP server and API: https://nectar-community.netlify.app (moving to loopdose.com).

MIT licensed.
