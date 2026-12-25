import test from 'node:test';
import assert from 'node:assert/strict';
import { g, S, P, go, drive } from './lib.js';
import { plan, metres, EV, F } from '../src/router.js';
import { Guide, reportsOnRoute } from '../src/guide.js';
import { loose } from '../src/search.js';
test('search forgives spelling', () => {
  assert.equal(loose('Chintapalle'), loose('Chinthapalli')); const f = P.chintapalli, top = q => S.find(q, f).slice(0, 4).map(x => x.name);
  for (const q of ['chintapalli', 'CHINTHAPALLE', 'చింతపల్లి', 'paderu', 'narsipatnam', 'lambasingi', 'apollo', 'petrol', 'araku', 'venkateshwarlu cloth']) { const t = Date.now(), r = top(q); console.log('  ', q, '->', r.join(' | '), Date.now() - t, 'ms'); assert.ok(r.length, q); }
  assert.match(top('chintapalle')[0], /chint/i); assert.match(top('paderu')[0], /^paderu$/i);
  assert.ok(S.nearby(['fuel'], f)[0].dist < 3000);
});
test('towns and villages never carry a phone number', () => { assert.deepEqual(S.rows.filter(r => r[1] === 0 && r[4]).map(r => r[0]), []); assert.equal(S.find('paderu', P.chintapalli)[0].phone, ''); assert.equal(S.find('Venkateshwarlu Cloth', P.chintapalli)[0].phone, '+91 94909 50920'); });
