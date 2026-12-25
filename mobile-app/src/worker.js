// Routing runs here, away from the screen, so that the map never stutters.
import { loadRoads, plan, shape, snap, speedOn, MODES } from './router.js';
let g; const map = l => new Map((l || []).filter(r => r[3] >= 2).map(r => [r[0] * 2 + r[1], r[2]])); // one slow vehicle may just be parked: two are needed
const jobs = {
  async load({ url }) { const r = await fetch(url); if (!r.ok) throw new Error('roads file ' + r.status); g = loadRoads(await r.arrayBuffer()); return { version: g.version, villages: g.villages, roads: g.nE }; },
  plan: ({ from, to, mode, heading, traffic, others }) => plan(g, from, to, mode, { heading, traffic: map(traffic), others }),
  // coloured lines for the live traffic on the map
  lines({ traffic }) {
    const f = []; for (const [id, s] of map(traffic)) { if (id >> 1 >= g.nE) continue; const q = s / speedOn(g, id, MODES.car); if (q > 1.5) continue; f.push({ type: 'Feature', properties: { c: s < 6 ? '#8c1408' : q < .4 ? '#d4311c' : q < .75 ? '#f0a020' : '#2f9e55' }, geometry: { type: 'LineString', coordinates: shape(g, id).map(p => [p[1], p[0]]) } }); }
    return { type: 'FeatureCollection', features: f };
  },
  road({ lat, lon }) { const [s] = snap(g, lat, lon, 'walk', { max: 40, want: 1 }); if (!s) return ''; const [n, r] = (g.names[g.ename[s.e]] || '\t').split('\t'); return n || r || ''; },
};
self.onmessage = async ({ data: { id, job, args } }) => { try { self.postMessage({ id, ok: await jobs[job](args) }); } catch (e) { self.postMessage({ id, error: String(e?.message || e) }); } };
