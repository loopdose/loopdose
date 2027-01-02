# Agent Skills

`loopdose/` helps an agent decide where to spend its next dollar, verify the outcome and recheck the choice when conditions change. Compare total cost per successful result under one acceptance rule locally, without an account. For a [support ticket routing audit](../examples/ticket-classification/README.md#reuse-the-audit-from-github-actions), the local example and GitHub Actions job work without a package install. The general measurement script needs the Python SDK (`loopdose>=0.7.0,<0.8`). For a public comparison without installing anything, [open the invoice OCR example](../docs/invoice-ocr-cost-per-correct-result.md).

It is also served at https://loopdose.com/skills/loopdose/SKILL.md. Both copies are kept identical by a check in Loopdose's own tests, and the Skill's tests run here against the SDK on every change.
