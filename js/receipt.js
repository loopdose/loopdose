// Copied from the Loopdose server by packages/sync-sdk.mjs. Do not edit here.
// Outcome Receipt: a minimized, self-reported record of one run under a Task
// Contract. It carries counts and costs, never documents, outputs, references
// or unit IDs. It is not signed, not independently checked and not a payment.
// Rules adopted from the Codex protocol candidate v0.1: money in integer
// millionths (micros), null means unknown, and the full cost per accepted
// outcome is given only when every cost and every unit is known.
import { createHash, randomUUID } from 'node:crypto';
import { validateContract } from './contract.js';

export const RECEIPT_VERSION = 'loopdose.receipt/0.1';
export const COST_KEYS = ['provider', 'compute', 'review', 'correction', 'other', 'setup'];
// Why a receipt replaces an earlier one of the same sender: an error found later,
// a cost that changed once the invoice arrived, or a recount. The earlier one
// stops counting; nothing is deleted.
export const CORRECTION_REASONS = ['late_error', 'cost_correction', 'count_correction', 'other'];
// synthetic_benchmark: a frozen generated test set; public_benchmark: a frozen set of real,
// openly licensed documents; production_reported: the caller's own production run.
const MODES = ['synthetic_benchmark', 'public_benchmark', 'production_reported'];
const SLUG = /^[a-z0-9][a-z0-9._-]{0,79}$/;
function fail(message) { throw Object.assign(Error(message), { status: 400 }); }
const micros = v => v === null || (Number.isSafeInteger(v) && v >= 0);

function canonical(v) {
  if (Array.isArray(v)) return '[' + v.map(canonical).join(',') + ']';
  if (v && typeof v === 'object') return '{' + Object.keys(v).sort().map(k => JSON.stringify(k) + ':' + canonical(v[k])).join(',') + '}';
  return JSON.stringify(v);
}
// Binds a receipt to the exact contract. Sorted keys, no spaces, UTF-8.
export function contractFingerprint(contractInput) {
  return 'sha256:' + createHash('sha256').update(canonical(validateContract(contractInput)), 'utf8').digest('hex');
}
// Binds a receipt to the evaluation only: unit, verifier, fields (type, tolerance,
// allow_unknown) and min_fields. Task wording, budget, volume, rights, the minimum
// acceptance rate and the evidence asked for are the agent's decision, not the
// rule, so they do not split runs measured under the same rule (D20).
export const EVALUATION_VERSION = 'loopdose.evaluation/0.1';
export function evaluationDefinition(contractInput) {
  const c = validateContract(contractInput);
  const { verifier, fields, min_fields } = c.acceptance;
  return { version: EVALUATION_VERSION, unit: c.unit, acceptance: { verifier, fields, min_fields } };
}
export function evaluationFingerprint(contractInput) {
  return 'sha256:' + createHash('sha256').update(canonical(evaluationDefinition(contractInput)), 'utf8').digest('hex');
}

export const outcomeReceiptSchema = {
  $schema: 'https://json-schema.org/draft/2020-12/schema',
  title: 'Loopdose Outcome Receipt 0.1',
  description: 'Unsigned self-report of one run under a Task Contract. Counts and costs only. Not independently checked, not a payment.',
  type: 'object', additionalProperties: false,
  required: ['schema_version', 'receipt_id', 'contract_fingerprint', 'capability', 'unit', 'verifier', 'evidence_mode', 'provenance', 'independent_status', 'payment_status', 'date_utc', 'attempted', 'accepted', 'acceptance_rate', 'meets_minimum', 'currency', 'cost_components_micros', 'full_cost_micros', 'cost_per_accepted_micros'],
  properties: {
    schema_version: { const: RECEIPT_VERSION },
    receipt_id: { type: 'string', format: 'uuid' },
    contract_fingerprint: { type: 'string', pattern: '^sha256:[0-9a-f]{64}$' },
    evaluation_fingerprint: { type: 'string', pattern: '^sha256:[0-9a-f]{64}$', description: 'Digest of the evaluation rule alone (unit, verifier, fields, min_fields). Runs under the same rule share it whatever their budget or volume. Optional for receipts from older SDKs.' },
    capability: { type: 'object', additionalProperties: false, required: ['id', 'version'], properties: { id: { type: 'string', pattern: SLUG.source }, version: { type: 'string', maxLength: 80 } } },
    unit: { type: 'string', maxLength: 60 },
    verifier: { const: 'field_match' },
    evidence_mode: { enum: MODES },
    provenance: { const: 'self_reported' },
    independent_status: { const: 'not_established' },
    payment_status: { const: 'not_evaluated' },
    date_utc: { type: 'string', format: 'date' },
    attempted: { type: 'integer', minimum: 1 },
    retries: { type: 'integer', minimum: 0, description: 'Extra attempts on units already tried. They add cost, never accepted results.' },
    accepted: { type: 'integer', minimum: 0 },
    acceptance_rate: { type: 'number', minimum: 0, maximum: 1 },
    meets_minimum: { type: ['boolean', 'null'], description: 'Null when the contract sets no minimum acceptance rate.' },
    currency: { enum: ['EUR', 'USD'] },
    cost_components_micros: { type: 'object', additionalProperties: false, required: COST_KEYS, properties: Object.fromEntries(COST_KEYS.map(k => [k, { type: ['integer', 'null'], minimum: 0 }])) },
    full_cost_micros: { type: ['integer', 'null'], minimum: 0 },
    cost_per_accepted_micros: { type: ['integer', 'null'], minimum: 0, description: 'Rounded down. Null if any cost is unknown or nothing was accepted.' },
    latency_ms: { type: ['integer', 'null'], minimum: 0 },
    corrects: { type: 'object', additionalProperties: false, required: ['receipt_id', 'reason'], description: 'This receipt replaces an earlier receipt you sent for the same capability and contract, for example when an accepted result turned out wrong later. The earlier one stops counting.',
      properties: { receipt_id: { type: 'string', format: 'uuid' }, reason: { enum: CORRECTION_REASONS } } }
  }
};

// verification: the result of verifyRun on the final attempt of every unit.
export function buildReceipt({ contract, verification, capability, mode = 'synthetic_benchmark', currency = 'EUR', costs = {}, retries = 0, latency_ms = null, date = new Date(), corrects = undefined }) {
  const c = validateContract(contract);
  if (!verification || !Number.isInteger(verification.attempted) || verification.attempted < 1 || !Number.isInteger(verification.accepted) || verification.accepted < 0 || verification.accepted > verification.attempted) fail('verification must come from verifyRun');
  if (!capability || !SLUG.test(capability.id || '') || typeof capability.version !== 'string' || !capability.version || capability.version.length > 80) fail('Invalid capability id or version');
  if (!MODES.includes(mode)) fail('Invalid evidence_mode');
  if (!['EUR', 'USD'].includes(currency)) fail('Invalid currency');
  if (!Number.isInteger(retries) || retries < 0) fail('Invalid retries');
  if (!micros(latency_ms)) fail('Invalid latency_ms');
  const components = {};
  for (const k of COST_KEYS) {
    const v = costs[k] === undefined ? null : costs[k];
    if (!micros(v)) fail('Invalid cost: ' + k);
    components[k] = v;
  }
  for (const k of Object.keys(costs)) if (!COST_KEYS.includes(k)) fail('Unknown cost: ' + k);
  const known = Object.values(components).every(v => v !== null);
  const full = known ? Object.values(components).reduce((a, b) => a + b, 0) : null;
  const { attempted, accepted } = verification;
  const min = c.acceptance.min_acceptance_rate;
  if (corrects !== undefined && (!corrects || typeof corrects.receipt_id !== 'string' || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(corrects.receipt_id) || !CORRECTION_REASONS.includes(corrects.reason) || Object.keys(corrects).some(k => !['receipt_id', 'reason'].includes(k)))) fail('Invalid corrects');
  return {
    schema_version: RECEIPT_VERSION, receipt_id: randomUUID(), contract_fingerprint: contractFingerprint(c),
    evaluation_fingerprint: evaluationFingerprint(c),
    capability: { id: capability.id, version: capability.version }, unit: c.unit, verifier: 'field_match',
    evidence_mode: mode, provenance: 'self_reported', independent_status: 'not_established', payment_status: 'not_evaluated',
    date_utc: date.toISOString().slice(0, 10), attempted, retries, accepted,
    acceptance_rate: Math.round(accepted / attempted * 10000) / 10000,
    meets_minimum: min === undefined ? null : accepted / attempted >= min,
    currency, cost_components_micros: components, full_cost_micros: full,
    cost_per_accepted_micros: full === null || accepted === 0 ? null : Math.floor(full / accepted),
    latency_ms,
    ...(corrects ? { corrects: { receipt_id: corrects.receipt_id, reason: corrects.reason } } : {})
  };
}
