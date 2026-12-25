import assert from 'node:assert/strict';
import fs from 'node:fs';
import { loadRoads, plan, metres, EV, F, turnBy } from '../src/router.js';
import { Guide, reportsOnRoute } from '../src/guide.js';
import { Search, loose } from '../src/search.js';
import { say } from '../src/words.js';
export const P = { chintapalli: { lat: 17.8705, lon: 82.3518 }, narsipatnam: { lat: 17.6673, lon: 82.6122 }, paderu: { lat: 18.0805, lon: 82.6645 }, munchingi: { lat: 18.3667, lon: 82.5 }, araku: { lat: 18.3333, lon: 82.8667 }, lambasingi: { lat: 17.8187, lon: 82.4919 } };
const b = fs.readFileSync('static/data/roads.bin'); export const g = loadRoads(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)); export const S = new Search(JSON.parse(fs.readFileSync('static/data/places.json', 'utf8')), g.villages);
export const go = (a, b, m = 'car', o = {}) => { const r = plan(g, P[a] || a, P[b] || b, m, o); assert.ok(r.routes, JSON.stringify(r)); return r.routes[0]; };

export function drive(route, { kmh = 40, jitter = 4, lang = 'en', each } = {}) {
  let seed = 3; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647 - .5, gd = new Guide(route, { lang, now: 0 }), said = [], outs = []; let at = 0, i = 0;
  for (let t = 1000; t < 6 * 3600e3; t += 1000) {
    at = Math.min(route.length, at + kmh / 3.6); while (i < route.pts.length - 2 && route.cum[i + 1] < at) i++;
    const f = (at - route.cum[i]) / (route.cum[i + 1] - route.cum[i] || 1), [y1, x1] = route.pts[i], [y2, x2] = route.pts[i + 1], fix = { lat: y1 + (y2 - y1) * f + rnd() * jitter / 55000, lon: x1 + (x2 - x1) * f + rnd() * jitter / 55000, acc: 8, speed: kmh / 3.6, heading: (Math.atan2((x2 - x1) * .95, y2 - y1) * 180 / Math.PI + 360) % 360, time: t };
    const o = gd.update(each ? each(fix, at, t) || fix : fix); outs.push(o); o.say.forEach(s => said.push([Math.round(at), s])); if (o.arrived || o.reroute) return { gd, said, outs, at, t, end: o };
  }
  return { gd, said, outs, at };
}
