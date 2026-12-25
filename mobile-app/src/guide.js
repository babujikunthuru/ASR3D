// Turn-by-turn guidance: takes one GPS position a second and says what to show and speak. No screen code here, so it can be tested alone.
import { metres, turnBy, bearing, EV } from './router.js';
import { say } from './words.js';

const VOICE = new Set([EV.bump, EV.rail, EV.ford, 7]);
export class Guide {
  constructor(route, { lang = 'en', now = Date.now(), quiet = false } = {}) {
    this.r = route; this.lang = lang; this.at = 0; this.seg = 0; this.off = 0; this.wrong = 0; this.speed = 0; this.t0 = now; this.last = null; this.said = new Map(); this.told = new Set(); this.step = 0;
    this.moving = 0; this.modelled = 0; this.slowSince = 0; this.askedJam = -Infinity; this.pings = []; this.enter = { at: 0, t: now, step: -1 }; this.extra = []; this.board = null; this.done = false; this.lastPing = now;
    this.hello = quiet ? null : say(lang, 'start', { d: route.length, name: route.dest?.name || '' });
  }
  setReports(list) { this.extra = list; } // [{at, kind, id}] reports from other people, placed on this route

  // nearest point of the route; looks close to the last position first, so that a road that comes back on itself is not mixed up
  locate(lat, lon, reach, heading = null, expect = this.at) {
    const { pts, cum } = this.r, kx = 111320 * Math.cos(lat * Math.PI / 180), ky = 110680;
    const scan = (lo, hi) => {
      let best = null;
      for (let i = lo; i < hi; i++) {
        const [y1, x1] = pts[i], [y2, x2] = pts[i + 1], dx = (x2 - x1) * kx, dy = (y2 - y1) * ky, qx = (lon - x1) * kx, qy = (lat - y1) * ky, L2 = dx * dx + dy * dy, t = L2 ? Math.max(0, Math.min(1, (qx * dx + qy * dy) / L2)) : 0, d = Math.hypot(qx - t * dx, qy - t * dy);
        const at = cum[i] + t * (cum[i + 1] - cum[i]), score = d + (heading !== null && L2 && Math.abs(turnBy(bearing(y1, x1, y2, x2), heading)) > 100 ? 30 : 0) + Math.min(18, Math.abs(at - expect) * .05);
        if (!best || score < best.score) best = { d, score, i, at: cum[i] + t * (cum[i + 1] - cum[i]), lat: y1 + (y2 - y1) * t, lon: x1 + (x2 - x1) * t, dir: bearing(y1, x1, y2, x2) };
      }
      return best;
    };
    let lo = this.seg, hi = this.seg; while (lo > 0 && cum[lo] > this.at - 60) lo--; while (hi < pts.length - 1 && cum[hi] < this.at + reach) hi++;
    const near = scan(lo, Math.max(hi, lo + 1)); if (near.d < 45) return near;
    const far = scan(0, pts.length - 1); return far.d < near.d - 25 ? far : near; // (hairpin legs run close together: direction and expected distance decide)
  }

  update(fix) {
    const r = this.r, now = fix.time, dt = this.last ? Math.max(.2, (now - this.last.time) / 1000) : 1, out = { say: [], reroute: false, arrived: false, askJam: false };
    if (this.hello) { out.say.push(this.hello); this.hello = null; }
    let v = fix.speed; if (v == null) v = this.last ? metres(this.last.lat, this.last.lon, fix.lat, fix.lon) / dt : 0;
    if (v * 3.6 < .8) v = 0;
    this.speed = v === 0 ? 0 : this.speed + (v - this.speed) * Math.min(1, dt * .6);
    const walk = r.mode === 'walk', acc = Math.min(fix.acc ?? 20, 100), heading = fix.heading != null && v > (walk ? .7 : 2) ? fix.heading : null, m = this.locate(fix.lat, fix.lon, Math.max(250, this.speed * dt * 3 + 150), heading, this.at + this.speed * dt), limit = Math.max(walk ? 25 : 32, acc * 1.3);
    const against = heading !== null && !walk && Math.abs(turnBy(m.dir, heading)) > 120;
    this.off = m.d > limit ? this.off + (m.d > 120 ? 2 : 1) : 0; this.wrong = against && m.d <= limit ? this.wrong + 1 : 0;
    const dest = r.dest, reachedPin = dest && metres(fix.lat, fix.lon, dest.lat, dest.lon) < Math.max(20, Math.min(acc, 35));
    if ((this.off >= 4 || this.wrong >= 5) && !reachedPin) { out.reroute = true; out.on = false; out.speed = this.speed * 3.6; out.pos = { lat: fix.lat, lon: fix.lon, heading: heading ?? m.dir }; this.last = fix; return out; }
    const on = m.d <= limit, before = this.at;
    if (on) { this.at = Math.max(m.at, this.at - 40); this.seg = m.i; }
    while (this.step < r.steps.length - 1 && r.steps[this.step].to <= this.at) this.step++; while (this.step > 0 && r.steps[this.step].from > this.at) this.step--;
    this.traffic(now, before);

    // time left: the plan's time, corrected by how this trip is really going
    const s = r.steps[this.step], frac = s.to > s.from ? (this.at - s.from) / (s.to - s.from) : 1, tHere = s.t0 + (s.t1 - s.t0) * Math.min(1, Math.max(0, frac));
    if (this.last) { this.moving = this.moving * .997 + dt; this.modelled = this.modelled * .997 + Math.max(0, tHere - (this.tPrev ?? tHere)); } this.tPrev = tHere;
    const pace = Math.max(.6, Math.min(2.5, (this.moving + 150) / (this.modelled + 150)));
    out.on = on; out.speed = this.speed * 3.6; out.at = this.at; out.left = Math.max(0, r.length - this.at); out.secs = Math.max(0, r.time - tHere) * pace; out.eta = now + out.secs * 1000; out.road = s.name; out.slow = s.speed;
    out.pos = on ? { lat: m.lat, lon: m.lon, heading: m.dir } : { lat: fix.lat, lon: fix.lon, heading: heading ?? m.dir };

    // next turn
    const i = r.turns.findIndex(t => t.at > this.at + 4), turn = i < 0 ? r.turns[r.turns.length - 1] : r.turns[i], togo = Math.max(0, turn.at - this.at);
    out.turn = turn; out.togo = togo; out.then = i >= 0 && r.turns[i + 1] && r.turns[i + 1].at - turn.at < 120 ? r.turns[i + 1] : null;
    if (on) {
      const fast = this.speed, nowAt = Math.max(walk ? 15 : 30, fast * 4.5), soon = Math.max(walk ? 60 : 180, fast * 15), phase = togo <= nowAt ? 3 : togo <= soon ? 2 : !walk && fast > 9 && togo <= 1050 && togo > 700 ? 1 : 0, had = this.said.get(turn) || 0;
      if (phase > had && (turn.type !== 'arrive' || phase === 2)) { this.said.set(turn, phase); out.say.push(say(this.lang, 'turn', { ...turn, d: phase === 3 ? 0 : togo, then: phase === 3 ? out.then : null })); }
      if (!walk && i > 0 && togo > 2000 && phase === 0 && this.at - r.turns[i - 1].at > 40 && this.at - r.turns[i - 1].at < 400 && !had) { this.said.set(turn, .5); out.say.push(say(this.lang, 'straight', { d: togo })); }
      // things ahead
      const lead = Math.max(walk ? 30 : 110, fast * 9); out.ahead = null;
      for (const e of this.merged()) {
        const d = e.at - this.at; if (d < -15) continue; if (d > Math.max(lead, 400)) break;
        if (e.kind >= 10) { if (d <= 12 && !this.told.has(e)) { this.told.add(e); if (e.kind === EV.village_in || !this.r.events.some(o => o.kind === EV.village_in && Math.abs(o.at - e.at) < 200)) this.board = { ...e, until: now + 9000 }; if (e.kind === EV.village_in) out.say.push(say(this.lang, 'enter', e)); } continue; }
        if (e.kind === EV.signal && walk || d < -5) continue;
        if (!out.ahead && d <= lead * 1.8) out.ahead = { ...e, d: Math.max(0, d) };
        if (d <= lead && !this.told.has(e)) { this.told.add(e); if (!walk && (VOICE.has(e.kind) || e.id) && togo > nowAt * 1.5) out.say.push(say(this.lang, 'warn', e)); }
      }
      const nv = r.events.find(e => e.kind === EV.village_in && e.at > this.at); out.nextVillage = nv ? { name: nv.name, te: nv.te, d: nv.at - this.at } : null;
      if (out.left < (walk ? 15 : 25) || reachedPin || out.left < 60 && v === 0 && dest && metres(fix.lat, fix.lon, dest.lat, dest.lon) < 60) { out.arrived = true; if (!this.done) { this.done = true; out.say.push(say(this.lang, 'arrive', r.turns[r.turns.length - 1])); } }
    }
    out.board = this.board && this.board.until > now ? this.board : null;
    // standing still on the road for a while: ask whether it is a jam
    if (!walk && on && this.speed * 3.6 < 4 && out.left > 150) { this.slowSince ||= now; if (now - this.slowSince > 75e3 && now - this.askedJam > 15 * 60e3) { this.askedJam = now; out.askJam = true; } } else this.slowSince = 0;
    this.last = fix; return out;
  }
  merged() { if (this.cacheOf !== this.extra) { this.cacheOf = this.extra; this.cache = [...this.r.events, ...this.extra].sort((a, b) => a.at - b.at); } return this.cache; }

  // speeds for the shared traffic map: [road piece, direction, km/h, time measured]
  traffic(now, before) {
    if (this.r.mode === 'walk') return; const s = this.r.steps, e = this.enter;
    if (e.step !== this.step) {
      const p = s[e.step]; if (p && e.at - p.from < 15 && p.to - e.at > 40 && this.step > e.step) this.pings.push([p.id >> 1, p.id & 1, Math.round((p.to - e.at) / Math.max(1, (now - e.t) / 1000) * 3.6), now]);
      this.enter = { at: this.at, t: now, step: this.step }; this.lastPing = now;
    } else if (now - this.lastPing > 30e3) { // crawling or stopped inside one long piece
      const kmh = (this.at - (this.lastAt ?? before)) / ((now - this.lastPing) / 1000) * 3.6; this.lastPing = now;
      this.pings.push([s[this.step].id >> 1, s[this.step].id & 1, Math.max(0, Math.round(kmh)), now]); this.lastAt = this.at; return;
    } else return;
    this.lastAt = this.at;
  }
  takePings() { const p = this.pings.filter(x => x[2] <= 160); this.pings = []; return p; }
}

// put reports from other people onto this route: near the line, and facing our way if the reporter gave a direction
export function reportsOnRoute(route, list) {
  const g = new Guide(route, { quiet: true }), out = [];
  for (const p of list) { const m = g.locate(p.lat, p.lon, route.length + 1); if (m.d < 28 && (p.heading == null || p.kind === 'bump' || p.kind === 'closed' || Math.abs(turnBy(p.heading, m.dir)) < 100)) out.push({ at: m.at, kind: 'r_' + p.kind, id: p.id, name: '', lat: p.lat, lon: p.lon }); }
  return out.sort((a, b) => a.at - b.at);
}
