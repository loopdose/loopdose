"""Built-in runners for common document providers, using YOUR keys.

Experimental: written against each provider's public API documentation and
tested with recorded response shapes, not yet against live accounts. Keys are
read from arguments you pass; they are never sent anywhere but the provider.
`cost_per_call` must be the price you pay; check the provider's pricing page.

Each runner maps provider fields to your contract fields through `field_map`
{contract_field: provider_field}. Defaults cover invoices (id, date, total).
"""
import base64
import hashlib
import hmac
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

from .measure import Runner


def _bytes(document):
    if isinstance(document, (bytes, bytearray)):
        return bytes(document)
    return Path(document).read_bytes()


def _post(url, body, headers, timeout=60, opener=urlopen):
    req = Request(url, data=body if isinstance(body, bytes) else json.dumps(body).encode(), headers=headers, method="POST")
    with opener(req, timeout=timeout) as r:
        return r.status, dict(r.headers), r.read()


def _mime(data):
    return "application/pdf" if data[:4] == b"%PDF" else "image/png" if data[:8] == b"\x89PNG\r\n\x1a\n" else "image/jpeg"


# --- Mistral OCR with document annotation (structured fields in one call) ---
def mistral_ocr(api_key, cost_per_call, field_map=None, currency="EUR", model="mistral-ocr-latest", opener=urlopen):
    fmap = field_map or {"invoice_number": "invoice_number", "date": "date", "total": "total"}
    schema = {"type": "object", "properties": {v: {"type": "string"} for v in fmap.values()}, "required": list(fmap.values())}

    def run(document):
        data = _bytes(document)
        mime = _mime(data)
        ref = "data:%s;base64,%s" % (mime, base64.b64encode(data).decode())
        doc = {"type": "document_url", "document_url": ref} if mime == "application/pdf" else {"type": "image_url", "image_url": ref}
        _, _, raw = _post("https://api.mistral.ai/v1/ocr", {
            "model": model, "document": doc,
            "document_annotation_format": {"type": "json_schema", "json_schema": {"name": "fields", "strict": True, "schema": schema}},
        }, {"Authorization": "Bearer " + api_key, "Content-Type": "application/json"}, opener=opener)
        ann = json.loads(raw).get("document_annotation") or "{}"
        got = json.loads(ann) if isinstance(ann, str) else ann
        return {k: got.get(v) for k, v in fmap.items()}

    return Runner("Mistral OCR (" + model + ")", run, cost_per_call, currency, capability_id="mistral-ocr", version=model)


# --- Azure AI Document Intelligence, prebuilt-invoice ---
def azure_invoice(endpoint, api_key, cost_per_call, field_map=None, currency="EUR", api_version="2024-11-30",
                  opener=urlopen, poll_seconds=1.0, max_polls=60):
    fmap = field_map or {"invoice_number": "InvoiceId", "date": "InvoiceDate", "total": "InvoiceTotal"}
    base = endpoint.rstrip("/")

    def value(f):
        if not f:
            return None
        for k in ("valueString", "valueDate", "valueNumber"):
            if k in f:
                return f[k]
        if "valueCurrency" in f:
            return f["valueCurrency"].get("amount")
        return f.get("content")

    def run(document):
        data = _bytes(document)
        status, headers, _ = _post("%s/documentintelligence/documentModels/prebuilt-invoice:analyze?api-version=%s" % (base, api_version),
                                   {"base64Source": base64.b64encode(data).decode()},
                                   {"Ocp-Apim-Subscription-Key": api_key, "Content-Type": "application/json"}, opener=opener)
        loc = headers.get("Operation-Location") or headers.get("operation-location")
        if not loc:
            raise RuntimeError("No Operation-Location (HTTP %s)" % status)
        for _ in range(max_polls):
            req = Request(loc, headers={"Ocp-Apim-Subscription-Key": api_key})
            with opener(req, timeout=60) as r:
                body = json.loads(r.read())
            if body.get("status") == "succeeded":
                docs = body.get("analyzeResult", {}).get("documents") or [{}]
                fields = docs[0].get("fields", {})
                return {k: value(fields.get(v)) for k, v in fmap.items()}
            if body.get("status") == "failed":
                raise RuntimeError("Analysis failed")
            time.sleep(poll_seconds)
        raise RuntimeError("Timed out waiting for analysis")

    return Runner("Azure Document Intelligence (prebuilt-invoice)", run, cost_per_call, currency,
                  capability_id="azure-docai", version=api_version)


# --- AWS Textract AnalyzeExpense (SigV4, no SDK needed) ---
def _sigv4(method, host, region, service, target, body, access_key, secret_key, session_token=None, now=None):
    t = now or datetime.now(timezone.utc)
    amz, day = t.strftime("%Y%m%dT%H%M%SZ"), t.strftime("%Y%m%d")
    headers = {"content-type": "application/x-amz-json-1.1", "host": host, "x-amz-date": amz, "x-amz-target": target}
    if session_token:
        headers["x-amz-security-token"] = session_token
    signed = ";".join(sorted(headers))
    canon = "\n".join([method, "/", "", "".join("%s:%s\n" % (k, headers[k]) for k in sorted(headers)), signed,
                       hashlib.sha256(body).hexdigest()])
    scope = "%s/%s/%s/aws4_request" % (day, region, service)
    to_sign = "\n".join(["AWS4-HMAC-SHA256", amz, scope, hashlib.sha256(canon.encode()).hexdigest()])
    k = ("AWS4" + secret_key).encode()
    for part in (day, region, service, "aws4_request"):
        k = hmac.new(k, part.encode(), hashlib.sha256).digest()
    sig = hmac.new(k, to_sign.encode(), hashlib.sha256).hexdigest()
    headers["authorization"] = "AWS4-HMAC-SHA256 Credential=%s/%s, SignedHeaders=%s, Signature=%s" % (access_key, scope, signed, sig)
    return headers


def textract_expense(access_key, secret_key, region, cost_per_call, field_map=None, currency="USD",
                     session_token=None, opener=urlopen):
    fmap = field_map or {"invoice_number": "INVOICE_RECEIPT_ID", "date": "INVOICE_RECEIPT_DATE", "total": "TOTAL"}
    host = "textract.%s.amazonaws.com" % region

    def run(document):
        body = json.dumps({"Document": {"Bytes": base64.b64encode(_bytes(document)).decode()}}).encode()
        headers = _sigv4("POST", host, region, "textract", "Textract.AnalyzeExpense", body, access_key, secret_key, session_token)
        _, _, raw = _post("https://" + host + "/", body, headers, opener=opener)
        out = {}
        for d in json.loads(raw).get("ExpenseDocuments", []):
            for f in d.get("SummaryFields", []):
                t = (f.get("Type") or {}).get("Text")
                if t and t not in out:
                    out[t] = (f.get("ValueDetection") or {}).get("Text")
        return {k: out.get(v) for k, v in fmap.items()}

    return Runner("AWS Textract AnalyzeExpense", run, cost_per_call, currency, capability_id="aws-textract-ocr", version="2018-06-27")
