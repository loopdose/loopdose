# loopdose (Python)

Read-only client for the LoopDose AI capability pricing index. No API key, no dependencies.

```
pip install loopdose
```

```python
from loopdose import LoopDose

ld = LoopDose()
print(ld.search("OCR", category="documents", limit=5))
print(ld.get("mistral-ocr"))
print(ld.compare("mistral-ocr", "tesseract-ocr"))
```

Set `LOOPDOSE_BASE_URL` or pass `base_url=` to use another endpoint.
Records are source-linked; pricing fields can be unknown. The API documents attributes and does not rank providers.
