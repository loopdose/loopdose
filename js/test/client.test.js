import { test } from "node:test";
import assert from "node:assert/strict";
import { LoopDose } from "../index.js";

function client() {
  const calls = [];
  const fetchImpl = async (url) => { calls.push(url); return { ok: true, status: 200, json: async () => ({ ok: true }) }; };
  return { ld: new LoopDose({ baseUrl: "https://example.test/", fetchImpl }), calls };
}

test("search builds query", async () => {
  const { ld, calls } = client();
  assert.deepEqual(await ld.search({ q: "OCR", category: "documents", limit: 5 }), { ok: true });
  assert.equal(calls[0], "https://example.test/api/capabilities?q=OCR&category=documents&limit=5");
});

test("get encodes id", async () => {
  const { ld, calls } = client();
  await ld.get("mistral ocr");
  assert.equal(calls[0], "https://example.test/api/capabilities/mistral%20ocr");
});

test("compare repeats id", async () => {
  const { ld, calls } = client();
  await ld.compare("a", "b");
  assert.equal(calls[0], "https://example.test/api/capabilities/compare?id=a&id=b");
});

test("compare rejects one id", () => {
  const { ld } = client();
  assert.throws(() => ld.compare("a"), RangeError);
});

test("search rejects bad category", () => {
  const { ld } = client();
  assert.throws(() => ld.search({ category: "music" }), RangeError);
});

test("http errors raise LoopDoseError", async () => {
  const fetchImpl = async () => ({ ok: false, status: 404, json: async () => ({}) });
  const ld = new LoopDose({ baseUrl: "https://example.test", fetchImpl });
  await assert.rejects(() => ld.get("missing"), { name: "LoopDoseError", status: 404 });
});
