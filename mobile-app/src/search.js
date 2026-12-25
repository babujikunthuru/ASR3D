// Finds places by name on the phone, forgiving spelling: Chintapalle = Chinthapalli, Vizag Rd = vizag road.
import { metres } from './router.js';
export const loose = s => s.toLowerCase().normalize('NFKD').replace(/[^a-z0-9\s]/g, ' ')
  .replace(/([tdbgkpcjs])h/g, '$1').replace(/w/g, 'v').replace(/z/g, 'j').replace(/ee|ii/g, 'i').replace(/oo|uu/g, 'u').replace(/aa/g, 'a').replace(/ck/g, 'k').replace(/y\b/g, 'i').replace(/e\b/g, 'i').replace(/([a-z])\1/g, '$1').replace(/\s+/g, ' ').trim();
const ALIAS = Object.fromEntries([['vizag', 'visakhapatnam'], ['vsp', 'visakhapatnam'], ['visakha', 'visakhapatnam'], ['rtc', 'apsrtc']].map(p => p.map(loose)));

export class Search {
  // rows: [name, kind, lat, lon, phone, telugu, source, other name, village index]
  constructor(data, villages) {
    this.kinds = data.kinds; this.rows = data.list; this.villages = villages;
    this.vkeys = villages.map(v => loose(v[0])); this.size = new Map(villages.map(v => [v[2] + ',' + v[3], v[4]]));
    this.keys = this.rows.map(r => ' ' + loose(r[0] + (r[7] ? ' ' + r[7] : ''))); this.own = this.rows.length;
  }
  // places an admin added, on top of the stored ones
  setAdded(list) {
    this.rows.length = this.keys.length = this.own;
    for (const p of list) { const k = this.kinds.indexOf(p.kind); let v = 0, d = 1e9; this.villages.forEach((q, i) => { const m = metres(p.lat, p.lon, q[2], q[3]); if (m < d) { d = m; v = i; } }); this.rows.push([p.name, k < 0 ? this.kinds.indexOf('place') : k, p.lat, p.lon, p.phone || '', p.te || '', 1, '', v, p.id]); this.keys.push(' ' + loose(p.name)); }
  }
  item(i, from) {
    const r = this.rows[i], v = this.villages[r[8]];
    return { i, name: r[0], kind: this.kinds[r[1]], lat: r[2], lon: r[3], phone: r[4], te: r[5], area: v && v[0] !== r[0] ? v[0] : '', dist: from ? metres(from.lat, from.lon, r[2], r[3]) : null, mine: r[6] === 1, ...(r[9] != null && { id: r[9] }) };
  }
  // from: where the person is; near places come first
  find(text, from, max = 25) {
    const te = text.trim(), isTe = /[\u0c00-\u0c7f]/.test(te); let words = loose(text).split(' ').filter(Boolean).map(w => [w, ...(ALIAS[w] ? [ALIAS[w]] : [])]); if (!words.length && !isTe) return [];
    const hits = [];
    for (let i = 0; i < this.rows.length; i++) {
      const r = this.rows[i]; let s = 0;
      if (isTe) { if (!r[5] || !r[5].includes(te)) continue; s = r[5] === te ? 50 : 30; }
      else {
        const k = this.keys[i], v = this.villages[r[8]]; let miss = 0;
        for (const ws of words) { let b = 0; for (const w of ws) { const at = k.indexOf(' ' + w); b = Math.max(b, at === 0 ? 14 : at > 0 ? 10 : w.length > 3 && k.includes(w) ? 4 : v && this.vkeys[r[8]].startsWith(w) ? 5 : 0); } if (!b) { miss = 1; break; } s += b; }
        if (miss) continue; if (words.length === 1 && words[0][1] ? k === ' ' + words[0][1] : k === ' ' + words.map(w => w[0]).join(' ')) s += 25;
      }
      if (r[1] === 0) { s += [30, 18, 6, 2][this.size.get(r[2] + ',' + r[3]) ?? 3]; }
      if (r[6] === 1) s += 5; if (from) s -= Math.min(22, Math.log2(1 + metres(from.lat, from.lon, r[2], r[3]) / 1000) * 3.2);
      hits.push([s, i]);
    }
    return hits.sort((a, b) => b[0] - a[0]).slice(0, max).map(h => this.item(h[1], from));
  }
  nearby(kinds, from, max = 25) {
    const ks = new Set(kinds.map(k => this.kinds.indexOf(k))), hits = [];
    this.rows.forEach((r, i) => { if (ks.has(r[1])) hits.push([metres(from.lat, from.lon, r[2], r[3]), i]); });
    return hits.sort((a, b) => a[0] - b[0]).slice(0, max).map(h => this.item(h[1], from));
  }
  villageAt(lat, lon) { let b = null, d = 1e9; for (const v of this.villages) { const m = metres(lat, lon, v[2], v[3]); if (m < d) { d = m; b = v; } } return b && { name: b[0], te: b[1], d }; }
}
