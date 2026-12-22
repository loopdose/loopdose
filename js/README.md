# loopdose (JavaScript)

Read-only client for the LoopDose AI capability pricing index. No API key, no dependencies. Node 18+ or any runtime with `fetch`.

```
npm install loopdose
```

```js
import { LoopDose } from "loopdose";

const ld = new LoopDose();
console.log(await ld.search({ q: "OCR", category: "documents", limit: 5 }));
console.log(await ld.get("mistral-ocr"));
console.log(await ld.compare("mistral-ocr", "tesseract-ocr"));
```

Set `LOOPDOSE_BASE_URL` or pass `{ baseUrl }` to use another endpoint.
Records are source-linked; pricing fields can be unknown. The API documents attributes and does not rank providers.
