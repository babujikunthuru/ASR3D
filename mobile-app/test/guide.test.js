import test from 'node:test';
import assert from 'node:assert/strict';
import { g, S, P, go, drive } from './lib.js';
import { plan, metres, EV, F } from '../src/router.js';
import { Guide, reportsOnRoute } from '../src/guide.js';
import { loose } from '../src/search.js';
test('a whole drive: right turns, no false reroute, arrival', () => {
  for (const [a, b, m] of [['chintapalli', 'narsipatnam', 'car'], ['narsipatnam', 'paderu', 'bike'], ['araku', 'paderu', 'bus']]) {
    const r = go(a, b, m), d = drive(r, { kmh: 36, jitter: 12 }); assert.ok(d.end?.arrived, `${a}-${b}: ${JSON.stringify(d.end)?.slice(0, 200)} at ${d.at} of ${r.length}`);
    for (const t of r.turns.slice(0, -1)) assert.ok(d.said.some(([p]) => p <= t.at + 6 && p > t.at - 260), `turn at ${t.at} announced`);
    if (a === 'chintapalli') { console.log(d.said.slice(0, 14).map(x => '  ' + x.join(': ')).join('\n')); console.log('  spoken lines', d.said.length, 'over', (r.length / 1000).toFixed(0), 'km;', 'pings', d.gd.pings.length); }
    const mid = d.outs[Math.floor(d.outs.length / 2)]; assert.ok(Math.abs(mid.speed - 36) < 2); assert.ok(mid.secs > 0);
  }
});
test('leaving the route asks for a new one within seconds', () => {
  const r = go('chintapalli', 'narsipatnam'); let t0 = 0; const d = drive(r, { each: (f, at, t) => { if (at > 5000) { t0 ||= t; return { ...f, lat: f.lat + (t - t0) / 1000 * .0001 }; } } }); assert.ok(d.end.reroute); assert.ok(d.t - t0 < 15000, `${d.t - t0} ms`);
});
test('weak GPS does not cause a new route', () => { const r = go('chintapalli', 'narsipatnam'); const d = drive(r, { each: (f, at) => at > 3000 && at < 6000 ? { ...f, lat: f.lat + .0006, acc: 80 } : f }); assert.ok(d.end.arrived); });
test('standing still asks about a jam once and sends a zero speed', () => {
  const r = go('chintapalli', 'narsipatnam'), gd = new Guide(r, { now: 0 }), [la, lo] = r.pts[40]; let asks = 0; for (let t = 1000; t < 200e3; t += 1000) asks += gd.update({ lat: la, lon: lo, acc: 5, speed: 0, time: t }).askJam; assert.equal(asks, 1); const p = gd.takePings(); assert.ok(p.length >= 3 && p.slice(1).every(x => x[2] === 0), JSON.stringify(p));
});
test('time left follows a slow trip', () => { const r = go('chintapalli', 'narsipatnam'), slow = drive(r, { kmh: 14, each: (f, at) => at > 9000 ? { ...f, lat: 0 } : f }), o = slow.outs.filter(x => x.on).pop(), planned = r.time * (1 - o.at / r.length); assert.ok(o.secs > planned * 1.4, `${o.secs} ${planned}`); });
test('reports from other people land on the route', () => { const r = go('chintapalli', 'narsipatnam'), [la, lo] = r.pts[100]; const l = reportsOnRoute(r, [{ id: 1, kind: 'jam', lat: la, lon: lo }, { id: 2, kind: 'jam', lat: la + .01, lon: lo + .01 }]); assert.deepEqual(l.map(x => x.id), [1]); assert.ok(Math.abs(l[0].at - r.cum[100]) < 30); });
test('Telugu voice', () => { const r = go('narsipatnam', 'chintapalli'), d = drive(r, { lang: 'te' }); assert.ok(d.said.every(([, s]) => /[\u0c00-\u0c7f]/.test(s) && !/undefined|NaN/.test(s)), d.said.find(([, s]) => !/[\u0c00-\u0c7f]/.test(s))); console.log(d.said.slice(0, 6).map(x => '  ' + x[1]).join('\n')); });
