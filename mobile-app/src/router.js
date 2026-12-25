// Finds routes on the phone itself, with no network. Reads roads.bin made by data-build/build_region.py.
const RAD = Math.PI / 180, KY = 110680;
export const F = { fwd: 1, back: 2, round: 4, bridge: 8, tunnel: 16, nocar: 32, nofoot: 64, link: 128, rough: 256, island: 512, nobike: 1024 };
export const EV = { bump: 1, signal: 2, rail: 3, toll: 4, bridge: 5, ford: 6, village_in: 10, village_out: 11 };
// cap: top speed km/h; f: speed compared with a car; no: roads that are closed to it; avoid: extra cost per road class (service, track)
export const MODES = {
  car: { cap: 90, f: .87, no: F.nocar, avoid: { 8: 1.3, 9: 1.8 } },
  bike: { cap: 55, f: .87, no: F.nobike, avoid: { 8: 1.2, 9: 1.4 } },
  bus: { cap: 55, f: .7, no: F.nocar, avoid: { 6: 1.6, 7: 3, 8: 2.5, 9: 4 } },
  walk: { cap: 4.8, f: 9, no: F.nofoot, avoid: {} },
};
export const metres = (la1, lo1, la2, lo2) => Math.hypot((la2 - la1) * KY, (lo2 - lo1) * 111320 * Math.cos(la1 * RAD));
export const bearing = (la1, lo1, la2, lo2) => (Math.atan2((lo2 - lo1) * Math.cos(la1 * RAD), la2 - la1) / RAD + 360) % 360;
export const turnBy = (from, to) => ((to - from + 540) % 360) - 180; // + is right, - is left

export function loadRoads(buf) {
  const hl = new DataView(buf).getUint32(0, true), h = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, hl)));
  const T = { i4: Int32Array, u4: Uint32Array, f4: Float32Array, u2: Uint16Array, i2: Int16Array, u1: Uint8Array }, g = { version: h.version, names: h.names, villages: h.villages };
  let o = 4 + hl;
  for (const [k, t, n] of h.arrays) { g[k] = new T[t](buf, o, n); o += (g[k].byteLength + 3) & ~3; }
  const E = g.nE = g.ea.length, N = g.nN = g.nlat.length;
  // pieces of road leaving each junction: id = piece*2 + direction (0 = as drawn, 1 = backwards)
  g.first = new Uint32Array(N + 1);
  for (let e = 0; e < E; e++) { g.first[g.ea[e] + 1]++; g.first[g.eb[e] + 1]++; }
  for (let i = 0; i < N; i++) g.first[i + 1] += g.first[i];
  g.out = new Uint32Array(2 * E); const at = g.first.slice();
  for (let e = 0; e < E; e++) { g.out[at[g.ea[e]]++] = 2 * e; g.out[at[g.eb[e]]++] = 2 * e + 1; }
  g.evFirst = new Uint32Array(E + 1);
  for (const e of g.evE) g.evFirst[e + 1]++;
  for (let i = 0; i < E; i++) g.evFirst[i + 1] += g.evFirst[i];
  g.bans = new Set(); g.banAt = new Set(); for (let i = 0; i < g.ban.length; i += 3) g.bans.add(`${g.ban[i]},${g.ban[i + 1]},${g.ban[i + 2]}`), g.banAt.add(g.ban[i + 1]);
  g.vmax = 0; for (const s of g.espd) if (s > g.vmax) g.vmax = s;
  buildGrid(g);
  g.cost = new Float64Array(2 * E + 1); g.parent = new Int32Array(2 * E + 1); g.stamp = new Uint32Array(2 * E + 1); g.done = new Uint32Array(2 * E + 1); g.run = 0;
  return g;
}

// points of a road piece, in travel direction, as [lat, lon]
export function shape(g, id) {
  const e = id >> 1, p = [[g.nlat[g.ea[e]] / 1e6, g.nlon[g.ea[e]] / 1e6]]; let y = g.nlat[g.ea[e]], x = g.nlon[g.ea[e]];
  for (let k = g.so[e]; k < g.so[e + 1]; k++) { y += g.sy[k]; x += g.sx[k]; p.push([y / 1e6, x / 1e6]); }
  p.push([g.nlat[g.eb[e]] / 1e6, g.nlon[g.eb[e]] / 1e6]);
  return id & 1 ? p.reverse() : p;
}

const CELL = 5000; // millionths of a degree, about 550 m
function buildGrid(g) {
  let n = 1e9, w = 1e9, s = -1e9, e = -1e9;
  for (let i = 0; i < g.nN; i++) { n = Math.min(n, g.nlat[i]); s = Math.max(s, g.nlat[i]); w = Math.min(w, g.nlon[i]); e = Math.max(e, g.nlon[i]); }
  const G = g.grid = { y0: n - 40000, x0: w - 40000 }; G.nx = Math.ceil((e + 40000 - G.x0) / CELL) + 1; G.ny = Math.ceil((s + 40000 - G.y0) / CELL) + 1;
  const count = new Uint32Array(G.nx * G.ny + 1), last = new Int32Array(G.nx * G.ny).fill(-1);
  const each = f => {
    last.fill(-1);
    for (let k = 0; k < g.nE; k++) {
      let y = g.nlat[g.ea[k]], x = g.nlon[g.ea[k]];
      for (let j = g.so[k]; j <= g.so[k + 1]; j++) {
        const end = j === g.so[k + 1], y2 = end ? g.nlat[g.eb[k]] : y + g.sy[j], x2 = end ? g.nlon[g.eb[k]] : x + g.sx[j];
        const cy1 = ((Math.min(y, y2) - G.y0) / CELL) | 0, cy2 = ((Math.max(y, y2) - G.y0) / CELL) | 0, cx1 = ((Math.min(x, x2) - G.x0) / CELL) | 0, cx2 = ((Math.max(x, x2) - G.x0) / CELL) | 0;
        for (let cy = cy1; cy <= cy2; cy++) for (let cx = cx1; cx <= cx2; cx++) { const c = cy * G.nx + cx; if (last[c] !== k) { last[c] = k; f(c, k); } }
        y = y2; x = x2;
      }
    }
  };
  each(c => count[c + 1]++);
  for (let i = 1; i < count.length; i++) count[i] += count[i - 1];
  G.start = count.slice(); G.items = new Uint32Array(count[count.length - 1]); const at = count.slice();
  each((c, k) => { G.items[at[c]++] = k; });
}

// nearest point on one road piece: {e, off (m from its start), d (m away), lat, lon, dir (bearing of the road there)}
export function onPiece(g, e, lat, lon) {
  const kx = 111320 * Math.cos(lat * RAD), py = lat * 1e6, px = lon * 1e6; let y = g.nlat[g.ea[e]], x = g.nlon[g.ea[e]], run = 0, best = null;
  for (let j = g.so[e]; j <= g.so[e + 1]; j++) {
    const end = j === g.so[e + 1], y2 = end ? g.nlat[g.eb[e]] : y + g.sy[j], x2 = end ? g.nlon[g.eb[e]] : x + g.sx[j];
    const dy = (y2 - y) * KY / 1e6, dx = (x2 - x) * kx / 1e6, qy = (py - y) * KY / 1e6, qx = (px - x) * kx / 1e6, L2 = dx * dx + dy * dy, t = L2 ? Math.max(0, Math.min(1, (qx * dx + qy * dy) / L2)) : 0, d = Math.hypot(qx - t * dx, qy - t * dy), L = Math.sqrt(L2);
    if (!best || d < best.d) best = { e, d, off: run + t * L, lat: (y + (y2 - y) * t) / 1e6, lon: (x + (x2 - x) * t) / 1e6, dir: (Math.atan2(dx, dy) / RAD + 360) % 360 };
    run += L; y = y2; x = x2;
  }
  best.off = Math.min(g.elen[e], best.off * g.elen[e] / (run || 1));
  return best;
}

// nearest usable roads, best first. heading (when moving) prefers the road that runs the same way
export function snap(g, lat, lon, mode, { heading = null, max = 4000, want = 4 } = {}) {
  const G = g.grid, M = MODES[mode], cy = Math.floor((lat * 1e6 - G.y0) / CELL), cx = Math.floor((lon * 1e6 - G.x0) / CELL), found = new Map(); let best = Infinity;
  for (let r = 0; r <= Math.ceil(max / 500) + 1; r++) {
    if (best < (r - 1) * 500) break;
    for (let y = cy - r; y <= cy + r; y++) for (let x = cx - r; x <= cx + r; x += (y === cy - r || y === cy + r || r === 0) ? 1 : 2 * r) {
      if (y < 0 || x < 0 || y >= G.ny || x >= G.nx) continue;
      for (let i = G.start[y * G.nx + x]; i < G.start[y * G.nx + x + 1]; i++) {
        const e = G.items[i]; if (found.has(e) || g.eflag[e] & (M.no | F.island)) continue;
        const s = onPiece(g, e, lat, lon); if (s.d > max) continue;
        s.score = s.d;
        if (heading !== null) { const f = g.eflag[e], a = Math.abs(turnBy(heading, s.dir)), ok = Math.min(f & 1 || mode === 'walk' ? a : 180, f & 2 || mode === 'walk' ? 180 - a : 180); s.score += ok > 45 ? 25 : 0; }
        found.set(e, s); best = Math.min(best, s.score);
      }
    }
  }
  return [...found.values()].sort((a, b) => a.score - b.score).slice(0, want);
}

const allowed = (g, id, mode, no) => !(g.eflag[id >> 1] & no) && (mode === 'walk' || g.eflag[id >> 1] & (id & 1 ? F.back : F.fwd));
export function speedOn(g, id, M, traffic) {
  let s = Math.min(M.cap, g.espd[id >> 1] * M.f); const t = traffic && traffic.get(id);
  if (t != null) s = Math.min(s, Math.max(3, t));
  return s;
}
function turnCost(g, from, to, mode) {
  if (mode === 'walk') return 0;
  if (from >> 1 === to >> 1) return 90;                                   // turning around on the road
  return 0;
}

// A* over road pieces (not junctions), so that banned turns and U-turns are respected
function search(g, A, B, mode, { heading = null, traffic = null, dear = null } = {}) {
  const M = MODES[mode], run = ++g.run, GOAL = 2 * g.nE, { cost, parent, stamp, done } = g, vmax = Math.min(M.cap, g.vmax * M.f) / 3.6;
  const by = B.lat * 1e6, bx = B.lon * 1e6, kx = 111320 * Math.cos(B.lat * RAD) / 1e6 * .985, ky = KY / 1e6 * .985;
  const heur = n => Math.hypot((g.nlat[n] - by) * ky, (g.nlon[n] - bx) * kx) / vmax;
  const time = (id, m) => m / speedOn(g, id, M, traffic) * 3.6 * (M.avoid[g.ecls[id >> 1]] || 1) * (dear && dear.has(id >> 1) ? 1.6 : 1);
  const hf = [], hi = []; let hn = 0, goalDir = 0;
  const push = (f, id) => { let i = hn++; while (i) { const p = (i - 1) >> 1; if (hf[p] <= f) break; hf[i] = hf[p]; hi[i] = hi[p]; i = p; } hf[i] = f; hi[i] = id; };
  const pop = () => { const top = hi[0], f = hf[--hn], id = hi[hn]; let i = 0; for (;;) { let c = 2 * i + 1; if (c >= hn) break; if (c + 1 < hn && hf[c + 1] < hf[c]) c++; if (hf[c] >= f) break; hf[i] = hf[c]; hi[i] = hi[c]; i = c; } hf[i] = f; hi[i] = id; return top; };
  const reach = (id, c, from, h) => { if (stamp[id] === run && cost[id] <= c) return; stamp[id] = run; cost[id] = c; parent[id] = from; push(c + h, id); };
  for (const d of [0, 1]) {
    const id = 2 * A.e + d; if (!allowed(g, id, mode, M.no)) continue;
    const left = d ? A.off : g.elen[A.e] - A.off, away = heading === null || mode === 'walk' ? 0 : Math.abs(turnBy(heading, d ? A.dir + 180 : A.dir)) > 110 ? 90 : 0;
    if (A.e === B.e && (d ? B.off <= A.off : B.off >= A.off)) { const c = time(id, Math.abs(B.off - A.off)) + away; if (stamp[GOAL] !== run || c < cost[GOAL]) { goalDir = d; reach(GOAL, c, -1 - d, 0); } }
    reach(id, time(id, left) + away, -1, heur(d ? g.ea[A.e] : g.eb[A.e]));
  }
  while (hn) {
    const s = pop(); if (done[s] === run) continue; done[s] = run;
    if (s === GOAL) {
      const path = []; let p = parent[GOAL]; if (p < 0) return { path: [2 * A.e + (-1 - p)], cost: cost[GOAL] };
      path.push(2 * B.e + goalDir); while (p >= 0) { path.push(p); p = parent[p]; }
      return { path: path.reverse(), cost: cost[GOAL] };
    }
    const u = s & 1 ? g.ea[s >> 1] : g.eb[s >> 1], c = cost[s], banned = mode !== 'walk' && g.banAt.has(u);
    for (let i = g.first[u]; i < g.first[u + 1]; i++) {
      const id = g.out[i], e = id >> 1; if (!allowed(g, id, mode, M.no)) continue;
      if (banned && g.bans.has(`${s >> 1},${u},${e}`)) continue;
      const t = c + turnCost(g, s, id, mode) + (mode === 'walk' ? 0 : 1);
      if (e === B.e) { const k = t + time(id, id & 1 ? g.elen[e] - B.off : B.off); if (stamp[GOAL] !== run || k < cost[GOAL]) { goalDir = id & 1; reach(GOAL, k, s, 0); } }
      if (done[id] !== run) reach(id, t + time(id, g.elen[e]), s, heur(id & 1 ? g.ea[e] : g.eb[e]));
    }
  }
  return null;
}

const nameOf = (g, i) => { const [n, r] = (g.names[i] || '\t').split('\t'); return n || r || ''; };
function pointAlong(p, dist, fromEnd) {
  const q = fromEnd ? [...p].reverse() : p; let left = dist;
  for (let i = 1; i < q.length; i++) { const d = metres(...q[i - 1], ...q[i]); if (d >= left && d) { const t = left / d; return [q[i - 1][0] + (q[i][0] - q[i - 1][0]) * t, q[i - 1][1] + (q[i][1] - q[i - 1][1]) * t]; } left -= d; }
  return q[q.length - 1];
}

// Everything guidance needs: line, distances, times, turns and things to warn about
export function describe(g, path, A, B, mode, traffic, dest) {
  const M = MODES[mode], pts = [], cum = [], steps = [], events = []; let run = 0, secs = 0;
  const add = (la, lo) => { const n = pts.length; if (n) { const d = metres(...pts[n - 1], la, lo); if (d < .05) return; run += d; } pts.push([la, lo]); cum.push(run); };
  path.forEach((id, k) => {
    const e = id >> 1, L = g.elen[e], back = id & 1, first = k === 0, last = k === path.length - 1;
    const pos = o => back ? L - o : o, from = first ? pos(A.off) : 0, to = last ? pos(B.off) : L;
    const p = shape(g, id), s0 = run; let at = 0;
    if (first) add(A.lat, A.lon);
    for (let i = 0; i < p.length; i++) { if (i) at += metres(...p[i - 1], ...p[i]); if (at > from - .01 && at < to + .01 || !first && i === 0) add(...p[i]); }
    if (last) add(B.lat, B.lon);
    const len = Math.max(0, to - from), sp = speedOn(g, id, M, traffic), t0 = secs, k1 = len ? (run - s0) / len : 1; secs += len / sp * 3.6;
    for (let i = g.evFirst[e]; i < g.evFirst[e + 1]; i++) {
      const o = pos(g.evO[i]); if (o < from || o > to) continue;
      let kind = g.evK[i]; if (kind >= 10 && back) kind = 21 - kind;
      if (kind === EV.signal && mode !== 'walk') secs += 15;
      const v = g.evV[i]; events.push({ at: s0 + (o - from) * k1, kind, v: kind >= 10 ? v : -1, name: kind >= 10 ? g.villages[v][0] : v ? g.names[v].split('\t')[1] : '', te: kind >= 10 ? g.villages[v][1] : '', len: kind === EV.bridge ? Math.round(L) : 0 });
    }
    steps.push({ id, from: s0, to: run, t0, t1: secs, name: nameOf(g, g.ename[e]), cls: g.ecls[e], flag: g.eflag[e], speed: sp });
  });
  // village boards: ignore dipping out of a village and straight back in
  events.sort((a, b) => a.at - b.at || a.kind - b.kind);
  for (let i = 0; i < events.length; i++) {
    const a = events[i]; if (a.kind !== EV.village_out) continue;
    const j = events.findIndex((b, x) => x > i && b.kind === EV.village_in); if (j < 0) continue;
    const between = events.slice(i + 1, j).some(b => b.kind >= 10);
    if (!between && events[j].v === a.v && events[j].at - a.at < 350) { events.splice(j, 1); events.splice(i, 1); i = -1; }
  }
  // a name board seen for less than 60 m is a corner of someone else's village
  for (let i = 0; i < events.length; i++) if (events[i].kind === EV.village_in) { const j = events.findIndex((b, x) => x > i && b.kind === EV.village_out && b.v === events[i].v); if (j > 0 && events[j].at - events[i].at < 60) { events.splice(j, 1); events.splice(i, 1); i--; } }
  // the same village again a moment later is not news
  const lastIn = new Map(); for (let i = 0; i < events.length; i++) { const e = events[i]; if (e.kind !== EV.village_in) continue; const p = lastIn.get(e.name); lastIn.set(e.name, e.at); if (p !== undefined && e.at - p < 2500) events.splice(i--, 1); }
  bends(pts, cum, events, mode); events.sort((a, b) => a.at - b.at);
  const turns = manoeuvres(g, path, steps, mode); const end = pts[pts.length - 1], pre = pointAlong(pts, 20, true), side = dest && metres(...end, dest.lat, dest.lon) > 6 ? Math.sign(turnBy(bearing(...pre, ...end), bearing(...end, dest.lat, dest.lon))) : 0;
  turns.push({ at: run, type: 'arrive', side, name: dest?.name || '' });
  return { mode, pts, cum, steps, events, turns, length: run, time: secs, map: g.version, dest, via: mainRoads(steps) };
}

function mainRoads(steps) {
  const m = new Map(); for (const s of steps) if (s.name) m.set(s.name, (m.get(s.name) || 0) + s.to - s.from);
  return [...m].sort((a, b) => b[1] - a[1]).slice(0, 2).map(x => x[0]);
}

// hairpins and tight ghat bends
function bends(pts, cum, events, mode) {
  if (mode === 'walk') return;
  let last = -1e9;
  for (let i = 1, j = 1; i < pts.length - 1; i++) {
    let sum = 0; for (j = i; j < pts.length - 1 && cum[j] - cum[i] < 45; j++) sum += turnBy(bearing(...pts[j - 1], ...pts[j]), bearing(...pts[j], ...pts[j + 1]));
    if (Math.abs(sum) > 115 && cum[i] - last > 120) { events.push({ at: cum[i], kind: 7, v: -1, name: '', te: '', len: 0, side: Math.sign(sum), auto: true }); last = cum[i]; i = j; }
  }
}

function manoeuvres(g, path, steps, mode) {
  const M = MODES[mode], out = []; let ring = null;
  for (let k = 1; k < path.length; k++) {
    const a = path[k - 1], b = path[k], u = b & 1 ? g.eb[b >> 1] : g.ea[b >> 1], pa = shape(g, a), pb = shape(g, b), at = steps[k].from;
    const inR = steps[k - 1].flag & F.round, outR = steps[k].flag & F.round;
    const inB = bearing(...pointAlong(pa, 22, true), ...pa[pa.length - 1]), outB = bearing(...pb[0], ...pointAlong(pb, 22, false)), d = turnBy(inB, outB);
    if (mode !== 'walk') {
      if (outR && !inR) { ring = { at, inB, exits: 0 }; continue; }
      if (ring) {
        let leave = 0; for (let i = g.first[u]; i < g.first[u + 1]; i++) { const id = g.out[i]; if (!(g.eflag[id >> 1] & F.round) && allowed(g, id, mode, M.no)) leave = 1; }
        ring.exits += leave;
        if (!outR) { out.push({ at: ring.at, type: 'round', exit: Math.max(1, ring.exits), angle: turnBy(ring.inB, outB), name: steps[k].name }); ring = null; }
        continue;
      }
    }
    if (a >> 1 === b >> 1) { out.push({ at, type: 'uturn', name: steps[k].name }); continue; }
    const others = []; for (let i = g.first[u]; i < g.first[u + 1]; i++) { const id = g.out[i]; if (id >> 1 === a >> 1 || id === b || !allowed(g, id, mode, M.no)) continue; const p = shape(g, id); others.push({ cls: g.ecls[id >> 1], d: turnBy(inB, bearing(...p[0], ...pointAlong(p, 22, false))) }); }
    if (!others.length) continue;
    const same = steps[k].name && steps[k].name === steps[k - 1].name, minor = others.every(o => o.cls > steps[k].cls + 1), x = Math.abs(d), side = d < 0 ? 'left' : 'right';
    if (x < 35) {
      const fork = others.filter(o => Math.abs(o.d) < 45 && Math.abs(o.d - d) < 60 && o.cls <= steps[k].cls + 1 && (mode !== 'walk'));
      if (fork.length && !(same && fork.every(o => o.cls > steps[k].cls))) out.push({ at, type: fork[0].d > d ? 'keep_left' : 'keep_right', name: steps[k].name });
      continue;
    }
    if (minor && steps[k].cls <= steps[k - 1].cls + 0 && steps[k].cls === steps[k - 1].cls && (same || !steps[k].name) && x < 100) continue; // the main road simply bends
    out.push({ at, type: x > 170 ? 'uturn' : `${x < 55 ? 'slight' : x > 130 ? 'sharp' : 'turn'}_${side}`, name: steps[k].name });
  }
  return out;
}

// from/to: {lat, lon}. Returns {routes:[best, other...]} or {error}
export function plan(g, from, to, mode, { heading = null, traffic = null, others = 0 } = {}) {
  const As = snap(g, from.lat, from.lon, mode, { heading }), Bs = snap(g, to.lat, to.lon, mode);
  if (!As.length) return { error: 'far_start' };
  if (!Bs.length) return { error: 'far_end' };
  let A, B, r = null;
  outer: for (B of Bs.slice(0, 3)) for (A of As.slice(0, 3)) if ((r = search(g, A, B, mode, { heading, traffic }))) break outer;
  if (!r) return { error: 'none' };
  const routes = [describe(g, r.path, A, B, mode, traffic, to)], dear = new Set(r.path.map(i => i >> 1));
  for (let k = 0; k < others; k++) {
    const q = search(g, A, B, mode, { heading, traffic, dear }); if (!q) break;
    const x = describe(g, q.path, A, B, mode, traffic, to), same = routes.map(o => { const ids = new Set(o.steps.map(s => s.id)); return x.steps.reduce((m, s) => m + (ids.has(s.id) ? s.to - s.from : 0), 0) / x.length; });
    q.path.forEach(i => dear.add(i >> 1));
    if (Math.max(...same) < .7 && x.time < routes[0].time * 1.5 + 120) routes.push(x);
  }
  return { routes: routes.sort((a, b) => a.time - b.time) };
}
