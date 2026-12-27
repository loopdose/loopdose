// The server returns contracts with a 0 budget or in any ECB currency; the SDK must accept them.
import test from 'node:test';
import assert from 'node:assert/strict';
import { validateContract } from '../index.js';

const base = { task: 'Extract invoice totals', unit: 'invoice', acceptance: { verifier: 'field_match', fields: [{ name: 'total', type: 'number' }] } };

test('contracts the server returns validate in the SDK', () => {
  for (const budget of [{ max_per_accepted: 0, currency: 'USD' }, { max_per_accepted: 0.006, currency: 'GBP' }])
    assert.deepEqual(validateContract({ ...base, budget }).budget, budget);
  for (const budget of [{ max_per_accepted: -1, currency: 'USD' }, { max_per_accepted: 1, currency: 'XXX' }])
    assert.throws(() => validateContract({ ...base, budget }));
});

test('allow_unknown: a null reference matches only an empty output (same rule as the server)', async () => {
  const { verifyRun } = await import('../verify.js');
  const c = { ...base, acceptance: { verifier: 'field_match', fields: [{ name: 'total', type: 'number', allow_unknown: true }] } };
  assert.equal(verifyRun(c, [{ output: {}, reference: { total: null } }]).accepted, 1);
  assert.equal(verifyRun(c, [{ output: { total: '1.471,89' }, reference: { total: null } }]).accepted, 0);
  assert.equal(verifyRun(base, [{ output: {}, reference: { total: null } }]).accepted, 0);
  assert.equal(validateContract({ ...base, recovery_owner: 'agent' }).recovery_owner, 'agent');
});
