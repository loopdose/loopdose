// Copied from the Loopdose server by packages/sync-sdk.mjs. Do not edit here.
// Loopdose Task Contract v0.1.
// One object describes what an agent wants done, when a result counts as
// accepted, how much it may pay and what evidence it needs. compare_outcomes,
// verify_run and request_quote all take this same object.

export const CONTRACT_VERSION = 'loopdose.task-contract/0.1';
export const MAX_TASK_LENGTH = 2000;
export const textLength = value => Array.from(value).length;
// Validate the original text; matching may translate it into a longer string.
export function validateTaskText(value, label = 'task') {
  if (typeof value !== 'string' || /[\x00-\x08\x0b\x0c\x0e-\x1f]/.test(value)) fail('Invalid ' + label);
  const size = textLength(value);
  if (size > MAX_TASK_LENGTH) fail(label + ' must contain at most ' + MAX_TASK_LENGTH + ' Unicode characters; received ' + size);
  return value;
}
export const FIELD_TYPES = ['text', 'id', 'number', 'date'];
// Six kinds of evidence, each saying what it shows. Not a reputation scale:
// a paid transaction proves a deal happened, not that the result was good.
//   documented            the provider's own public documentation
//   provider_submitted    figures the provider sends, with stated provenance
//   measured_execution    an independent benchmark under controlled conditions
//   reported_production   behaviour reported from real operations
//   accepted_outcome      a result checked against a valid reference
//   external_transaction  a real economic exchange, recorded apart from tests
export const EVIDENCE_LEVELS = ['documented', 'provider_submitted', 'measured_execution', 'reported_production', 'accepted_outcome', 'external_transaction'];
// USD first (the unit agents pay in), then EUR and every currency with an ECB
// daily reference rate (checked 21-12-2026), so costs can be shown in any of them.
export const CURRENCIES = ['USD', 'EUR', 'JPY', 'CZK', 'DKK', 'GBP', 'HUF', 'PLN', 'RON', 'SEK', 'CHF', 'ISK', 'NOK', 'TRY',
  'AUD', 'BRL', 'CAD', 'CNY', 'HKD', 'IDR', 'ILS', 'INR', 'KRW', 'MXN', 'MYR', 'NZD', 'PHP', 'SGD', 'THB', 'ZAR'];

export const taskContractSchema = {
  $id: 'https://loopdose.com/schemas/task-contract-0.1.json',
  title: 'Loopdose Task Contract',
  type: 'object',
  required: ['task', 'unit', 'acceptance'],
  additionalProperties: false,
  properties: {
    version: { const: CONTRACT_VERSION, description: 'Contract format version. Optional; defaults to the current one.' },
    task: { type: 'string', minLength: 5, maxLength: MAX_TASK_LENGTH, description: 'What the agent needs done, in plain words. Maximum 2000 Unicode characters; never truncated.' },
    unit: { type: 'string', minLength: 1, maxLength: 60, description: 'One unit of work, e.g. "invoice", "audio minute".' },
    acceptance: {
      type: 'object',
      description: 'The rule that decides whether one unit of output counts as a correct result.',
      required: ['verifier', 'fields'],
      additionalProperties: false,
      properties: {
        verifier: { const: 'field_match', description: 'How outputs are checked: field_match compares each named field with the reference value.' },
        fields: {
          type: 'array', minItems: 1, maxItems: 30, description: 'The fields every output must carry, e.g. total and invoice_date.',
          items: {
            type: 'object', required: ['name', 'type'], additionalProperties: false,
            properties: {
              name: { type: 'string', pattern: '^[a-z][a-z0-9_]{0,39}$', description: 'Field name in snake_case, the same key in output and reference.' },
              type: { enum: FIELD_TYPES, description: 'How the field is compared: text ignores case, accents and punctuation; id compares letters and digits only, ignoring case and separators; number must be within tolerance; date must be the same calendar date.' },
              tolerance: { type: 'number', minimum: 0, maximum: 1000, description: 'Absolute tolerance for number fields. Default 0.01.' },
              allow_unknown: { type: 'boolean', description: 'If true, a reference of null means the value cannot be known from the input (for example a page that does not show it). The output then matches only when it is empty (null, missing or blank): a tool that invents a value fails. Default false: a null reference never matches.' }
            }
          }
        },
        min_fields: { type: 'integer', minimum: 1, description: 'Fields that must match for a unit to be accepted. Default: all.' },
        min_acceptance_rate: { type: 'number', exclusiveMinimum: 0, maximum: 1, description: 'Share of units that must be accepted for a capability to be eligible, e.g. 0.99. Optional.' }
      }
    },
    volume: { type: 'integer', minimum: 1, maximum: 100000000, description: 'Units you expect to process, used to estimate total cost.' },
    budget: {
      type: 'object', required: ['max_per_accepted', 'currency'], additionalProperties: false,
      description: 'Your cap on cost per correct result.',
      properties: { max_per_accepted: { type: 'number', minimum: 0, maximum: 1000000, description: 'Maximum cost per accepted result; 0 requires zero full cost, not merely zero provider fees.' }, currency: { enum: CURRENCIES, description: 'ISO 4217 code of max_per_accepted.' } }
    },
    rights: {
      type: 'object', additionalProperties: false,
      description: 'What a provider may do with your data.',
      properties: { data_retention: { enum: ['none', 'transient', 'provider_policy'], description: 'Data retention you require from the provider: none, transient, or provider_policy (whatever its own terms allow).' }, training_use: { enum: ['forbidden', 'allowed'], description: 'Whether the provider may train on your data.' } }
    },
    recovery_owner: { enum: ['provider', 'operator', 'agent', 'shared'], description: 'Who must detect, retry or undo a failed or wrong result: the provider, the operator, the calling agent, or shared. Recovery costs are attributed to the route that caused them.' },
    evidence_required: { enum: EVIDENCE_LEVELS, description: 'Weakest evidence you accept for a price or result: documented, provider_submitted, measured_execution, reported_production, accepted_outcome, external_transaction.' }
  }
};

function fail(message) { throw Object.assign(Error(message), { status: 400 }); }
const plain = x => x && typeof x === 'object' && !Array.isArray(x);
const cleanText = (x, min, max, label) => {
  if (typeof x !== 'string' || /[\x00-\x08\x0b\x0c\x0e-\x1f]/.test(x)) fail('Invalid ' + label);
  const t = x.trim();
  const size = label === 'task' ? textLength(t) : t.length;
  if (size < min || size > max) fail('Invalid ' + label);
  return t;
};
function only(obj, keys, label) {
  for (const k of Object.keys(obj)) if (!keys.includes(k)) fail('Unknown field in ' + label + ': ' + k);
}

// Returns a normalized copy or throws a 400 error. Never mutates its input.
export function validateContract(input) {
  if (!plain(input)) fail('Task contract must be an object');
  only(input, Object.keys(taskContractSchema.properties), 'contract');
  if (input.version !== undefined && input.version !== CONTRACT_VERSION) fail('Unsupported contract version');
  const out = { version: CONTRACT_VERSION, task: cleanText(validateTaskText(input.task), 5, MAX_TASK_LENGTH, 'task'), unit: cleanText(input.unit, 1, 60, 'unit') };

  const a = input.acceptance;
  if (!plain(a)) fail('acceptance is required');
  only(a, ['verifier', 'fields', 'min_fields', 'min_acceptance_rate'], 'acceptance');
  if (a.verifier !== 'field_match') fail('Only the field_match verifier is available');
  if (!Array.isArray(a.fields) || a.fields.length < 1 || a.fields.length > 30) fail('acceptance.fields needs 1 to 30 fields');
  const names = new Set();
  const fields = a.fields.map(f => {
    if (!plain(f)) fail('Invalid acceptance field');
    only(f, ['name', 'type', 'tolerance', 'allow_unknown'], 'acceptance field');
    if (typeof f.name !== 'string' || !/^[a-z][a-z0-9_]{0,39}$/.test(f.name)) fail('Invalid field name');
    if (names.has(f.name)) fail('Duplicate field name: ' + f.name);
    names.add(f.name);
    if (!FIELD_TYPES.includes(f.type)) fail('Invalid field type for ' + f.name);
    const field = { name: f.name, type: f.type };
    if (f.tolerance !== undefined) {
      if (f.type !== 'number' || typeof f.tolerance !== 'number' || !(f.tolerance >= 0 && f.tolerance <= 1000)) fail('Invalid tolerance for ' + f.name);
      field.tolerance = f.tolerance;
    }
    if (f.allow_unknown !== undefined) {
      if (typeof f.allow_unknown !== 'boolean') fail('Invalid allow_unknown for ' + f.name);
      if (f.allow_unknown) field.allow_unknown = true;
    }
    return field;
  });
  const minFields = a.min_fields ?? fields.length;
  if (!Number.isInteger(minFields) || minFields < 1 || minFields > fields.length) fail('Invalid acceptance.min_fields');
  out.acceptance = { verifier: 'field_match', fields, min_fields: minFields };
  if (a.min_acceptance_rate !== undefined) {
    if (typeof a.min_acceptance_rate !== 'number' || !(a.min_acceptance_rate > 0 && a.min_acceptance_rate <= 1)) fail('Invalid acceptance.min_acceptance_rate');
    out.acceptance.min_acceptance_rate = a.min_acceptance_rate;
  }

  if (input.volume !== undefined) {
    if (!Number.isInteger(input.volume) || input.volume < 1 || input.volume > 100000000) fail('Invalid volume');
    out.volume = input.volume;
  }
  if (input.budget !== undefined) {
    const b = input.budget;
    if (!plain(b)) fail('Invalid budget');
    only(b, ['max_per_accepted', 'currency'], 'budget');
    if (typeof b.max_per_accepted !== 'number' || !(b.max_per_accepted >= 0 && b.max_per_accepted <= 1000000)) fail('Invalid budget.max_per_accepted');
    if (!CURRENCIES.includes(b.currency)) fail('Invalid budget.currency');
    out.budget = { max_per_accepted: b.max_per_accepted, currency: b.currency };
  }
  if (input.rights !== undefined) {
    const r = input.rights;
    if (!plain(r)) fail('Invalid rights');
    only(r, ['data_retention', 'training_use'], 'rights');
    if (r.data_retention !== undefined && !['none', 'transient', 'provider_policy'].includes(r.data_retention)) fail('Invalid rights.data_retention');
    if (r.training_use !== undefined && !['forbidden', 'allowed'].includes(r.training_use)) fail('Invalid rights.training_use');
    out.rights = { ...r };
  }
  if (input.recovery_owner !== undefined) {
    if (!['provider', 'operator', 'agent', 'shared'].includes(input.recovery_owner)) fail('Invalid recovery_owner');
    out.recovery_owner = input.recovery_owner;
  }
  if (input.evidence_required !== undefined) {
    if (!EVIDENCE_LEVELS.includes(input.evidence_required)) fail('Invalid evidence_required');
    out.evidence_required = input.evidence_required;
  }
  return out;
}
