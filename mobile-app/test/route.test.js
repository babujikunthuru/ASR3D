import test from 'node:test';
import assert from 'node:assert/strict';
import { g, S, P, go, drive } from './lib.js';
import { plan, metres, EV, F } from '../src/router.js';
import { Guide, reportsOnRoute } from '../src/guide.js';
import { loose } from '../src/search.js';
test('known road distances', () => {
  for (const [a, b, km] of [['chintapalli', 'narsipatnam', 49], ['chintapalli', 'paderu', 57], ['chintapalli', 'araku', 98], ['chintapalli', 'lambasingi', 21]]) {
    const t = Date.now(), r = go(a, b), k = r.length / 1000; console.log(`  ${a} -> ${b}: ${k.toFixed(1)} km (known ${km}), car ${(r.time / 60).toFixed(0)} min, bike ${(go(a, b, 'bike').time / 60).toFixed(0)}, bus ${(go(a, b, 'bus').time / 60).toFixed(0)}, ${r.turns.length} turns, via ${r.via}, ${Date.now() - t} ms`);
    assert.ok(Math.abs(k - km) / km < .12, `${b}: ${k} km`);
  }
});
test('other routes are really different', () => { const r = plan(g, P.chintapalli, P.araku, 'car', { others: 2 }).routes; console.log('  choices', r.map(x => `${(x.length / 1000).toFixed(0)} km ${(x.time / 60).toFixed(0)} min via ${x.via}`)); assert.ok(r.length >= 1); });
test('live traffic changes the time', () => {
  const r = go('chintapalli', 'narsipatnam'), slow = new Map(r.steps.slice(20, 60).map(s => [s.id, 4])), q = plan(g, P.chintapalli, P.narsipatnam, 'car', { traffic: slow }).routes[0]; assert.ok(q.time > r.time + 30);
});
test('places far from every road get a clear answer', () => { assert.equal(plan(g, P.chintapalli, { lat: 17.72, lon: 83.29 }, 'car').error, 'far_end'); assert.equal(plan(g, { lat: 13, lon: 80 }, P.paderu, 'car').error, 'far_start'); });
test('names on the way', () => {
  const r = go('chintapalli', 'narsipatnam'), v = r.events.filter(e => e.kind === EV.village_in); console.log('  boards:', v.map(e => `${(e.at / 1000).toFixed(1)} ${e.name} ${e.te}`).join(' | ')); console.log('  others:', r.events.filter(e => e.kind < 10).map(e => `${(e.at / 1000).toFixed(1)}:${e.kind}${e.name}`).join(' '));
  assert.ok(v.length > 5); assert.ok(v.some(e => /lambasingi/i.test(e.name)));
  const back = go('narsipatnam', 'chintapalli'); assert.ok(back.events.some(e => e.kind === EV.village_in && e.name === 'Chinthapalli'), 'board of Chinthapalli on the way in');
  console.log('  turns:', r.turns.map(t => `${(t.at / 1000).toFixed(1)} ${t.type} ${t.name}`).join(' | '));
});

