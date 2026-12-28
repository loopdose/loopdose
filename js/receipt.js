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
// An operator's own route, not in the catalog, is named "own.<name>" (D20, L199).
// Such receipts are kept apart, marked unreviewed, and never count in any public answer.
export const OWN_ROUTE_PREFIX = 'own.';
export const isOwnRoute = id => typeof id === 'string' && id.startsWith(OWN_ROUTE_PREFIX) && id.length > OWN_ROUTE_PREFIX.length && SLUG.test(id);
// Optional composition of the route, sent only with the operator's separate permission.
// source says whether the stage was seen in the run (observed) or stated by the operator (declared).
export const ROUTE_ROLES = ['ocr', 'extraction', 'model', 'review', 'tool', 'other'];
export const ROUTE_SOURCES = ['observed', 'declared'];
const ROUTE_NAME = /^[a-z0-9][a-z0-9._-]{0,59}$/;
// Sample conditions and cost basis (L201): the same rule on clean invoices and on degraded
// scans does not show the same performance, and an invoice total is not a list-price estimate.
export const DOCUMENT_QUALITY = ['clean', 'mixed', 'degraded', 'unknown'];
export const COST_BASIS = ['invoice', 'list_price', 'estimate', 'unknown'];
const LANG = /^[a-z]{2,3}$/;
const DAY = /^\d{4}-\d{2}-\d{2}$/;
export function validateConditions(c) {
  const keys = ['document_quality', 'languages', 'period_start', 'period_end', 'cost_basis'];
  if (!c || typeof c !== 'object' || Array.isArray(c) || Object.keys(c).some(k => !keys.includes(k)) || !Object.keys(c).length) fail('Invalid conditions');
  if (c.document_quality !== undefined && !DOCUMENT_QUALITY.includes(c.document_quality)) fail('Invalid conditions.document_quality');
  if (c.cost_basis !== undefined && !COST_BASIS.includes(c.cost_basis)) fail('Invalid conditions.cost_basis');
  if (c.languages !== undefined && (!Array.isArray(c.languages) || !c.languages.length || c.languages.length > 10 || c.languages.some(l => !LANG.test(l)) || new Set(c.languages).size !== c.languages.length)) fail('Invalid conditions.languages');
  for (const k of ['period_start', 'period_end']) if (c[k] !== undefined && (typeof c[k] !== 'string' || !DAY.test(c[k]) || Number.isNaN(Date.parse(c[k] + 'T00:00:00Z')))) fail('Invalid conditions.' + k);
  if (c.period_start && c.period_end && c.period_start > c.period_end) fail('conditions.period_start is after period_end');
  return Object.fromEntries(keys.filter(k => c[k] !== undefined).map(k => [k, k === 'languages' ? [...c[k]].sort() : c[k]]));
}
export function validateRoute(route) {
  if (!route || typeof route !== 'object' || Array.isArray(route) || Object.keys(route).some(k => k !== 'stages')) fail('Invalid route');
  if (!Array.isArray(route.stages) || route.stages.length < 1 || route.stages.length > 8) fail('route.stages needs 1 to 8 stages');
  return { stages: route.stages.map(st => {
    if (!st || typeof st !== 'object' || Array.isArray(st) || Object.keys(st).some(k => !['role', 'capability_id', 'provider', 'version', 'source'].includes(k))) fail('Invalid route stage');
    if (!ROUTE_ROLES.includes(st.role) || !ROUTE_SOURCES.includes(st.source)) fail('Invalid route stage role or source');
    if (st.capability_id !== undefined && !SLUG.test(String(st.capability_id))) fail('Invalid route stage capability_id');
    if (st.provider !== undefined && !ROUTE_NAME.test(String(st.provider))) fail('Invalid route stage provider');
    if (st.version !== undefined && (typeof st.version !== 'string' || !st.version || st.version.length > 80)) fail('Invalid route stage version');
    return Object.fromEntries(['role', 'capability_id', 'provider', 'version', 'source'].filter(k => st[k] !== undefined).map(k => [k, st[k]]));
  }) };
}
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
    capability: { type: 'object', additionalProperties: false, required: ['id', 'version'], properties: { id: { type: 'string', pattern: SLUG.source, description: 'A catalog id, or own.<name> for your own route (kept private and unreviewed).' }, version: { type: 'string', maxLength: 80 } } },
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
    conditions: { type: 'object', additionalProperties: false, minProperties: 1, description: 'Optional sample conditions and cost basis, so runs on different samples are not pooled as if equal.',
      properties: { document_quality: { enum: DOCUMENT_QUALITY }, languages: { type: 'array', minItems: 1, maxItems: 10, uniqueItems: true, items: { type: 'string', pattern: LANG.source } },
        period_start: { type: 'string', pattern: DAY.source }, period_end: { type: 'string', pattern: DAY.source },
        cost_basis: { enum: COST_BASIS, description: 'invoice: the amount billed; list_price: published prices × usage; estimate: neither.' } } },
    route: { type: 'object', additionalProperties: false, required: ['stages'], description: 'Optional stages of the route (OCR, model, review…), sent only with route_consent. Business information of the operator: kept private, never published.',
      properties: { stages: { type: 'array', minItems: 1, maxItems: 8, items: { type: 'object', additionalProperties: false, required: ['role', 'source'],
        properties: { role: { enum: ROUTE_ROLES }, capability_id: { type: 'string', pattern: SLUG.source }, provider: { type: 'string', pattern: ROUTE_NAME.source }, version: { type: 'string', maxLength: 80 }, source: { enum: ROUTE_SOURCES, description: 'observed: seen in the run; declared: stated by the operator.' } } } } } },
    corrects: { type: 'object', additionalProperties: false, required: ['receipt_id', 'reason'], description: 'This receipt replaces an earlier receipt you sent for the same capability and contract, for example when an accepted result turned out wrong later. The earlier one stops counting.',
      properties: { receipt_id: { type: 'string', format: 'uuid' }, reason: { enum: CORRECTION_REASONS } } }
  }
};

// verification: the result of verifyRun on the final attempt of every unit.
export function buildReceipt({ contract, verification, capability, mode = 'synthetic_benchmark', currency = 'EUR', costs = {}, retries = 0, latency_ms = null, date = new Date(), corrects = undefined, route = undefined, conditions = undefined }) {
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
    ...(corrects ? { corrects: { receipt_id: corrects.receipt_id, reason: corrects.reason } } : {}),
    ...(route !== undefined ? { route: validateRoute(route) } : {}),
    ...(conditions !== undefined ? { conditions: validateConditions(conditions) } : {})
  };
}
