import test from 'node:test';
import assert from 'node:assert/strict';
import { g, S, P, go, drive } from './lib.js';
import { plan, metres, EV, F } from '../src/router.js';
import { Guide, reportsOnRoute } from '../src/guide.js';
import { loose } from '../src/search.js';
test('every route is one unbroken legal line', () => {
  let seed = 1001; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  let done = 0;
  for (let i = 0; i < 30; i++) {
    const pick = () => { const v = g.villages[Math.floor(rnd() * g.villages.length)]; return { lat: v[2], lon: v[3] }; }, mode = ['car', 'bike', 'bus', 'walk'][i % 4], a = pick(); let b = pick();
    if (mode === 'walk') b = { lat: a.lat + (rnd() - .5) * .08, lon: a.lon + (rnd() - .5) * .08 };
    const { routes, error } = plan(g, a, b, mode); if (error) continue; const r = routes[0]; done++;
    for (let k = 1; k < r.steps.length; k++) { const p = r.steps[k - 1].id, q = r.steps[k].id; assert.equal(p & 1 ? g.ea[p >> 1] : g.eb[p >> 1], q & 1 ? g.eb[q >> 1] : g.ea[q >> 1], 'pieces join'); }
    if (mode !== 'walk') for (const s of r.steps) { assert.ok(s.flag & (s.id & 1 ? F.back : F.fwd), 'never against a one-way'); assert.ok(!(s.flag & (mode === 'bike' ? F.nobike : F.nocar))); }
    for (let k = 1; k < r.pts.length; k++) assert.ok(metres(...r.pts[k - 1], ...r.pts[k]) < 3700, 'no jumps');
    assert.ok(Math.abs(r.length - r.steps.reduce((m, s) => m + metresOf(s), 0)) / r.length < .02 || r.length < 100);
    for (let k = 1; k < r.events.length; k++) assert.ok(r.events[k].at >= r.events[k - 1].at);
  }
  function metresOf(s) { return s.to - s.from; }
  console.log('  routes found', done, 'of 30'); assert.ok(done >= 25);
});
