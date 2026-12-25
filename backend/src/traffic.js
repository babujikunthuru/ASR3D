// Live traffic made from the phones that are navigating right now, the same idea Google uses.
// Kept in memory only: it is worthless after a few minutes, and no name or account is ever stored with a speed.
const KEEP = 10 * 60e3, MAX_ROADS = 20000;

export function trafficStore(now = Date.now) {
  const roads = new Map(); // "mapVersion|edge|direction" -> Map(trip -> {speed, t})
  function sweep() {
    const old = now() - KEEP;
    for (const [k, trips] of roads) {
      for (const [id, p] of trips) if (p.t < old) trips.delete(id);
      if (!trips.size) roads.delete(k);
    }
  }
  return {
    add(version, trip, pings) {
      let n = 0;
      for (const p of pings) {
        if (!Array.isArray(p)) continue;
        const [edge, dir, speed, ago] = p;
        if (!Number.isInteger(edge) || edge < 0 || (dir !== 0 && dir !== 1) || !(speed >= 0 && speed <= 160) || !(ago >= 0 && ago * 1000 < KEEP)) continue;
        const k = `${version}|${edge}|${dir}`, t = now() - ago * 1000;
        let trips = roads.get(k);
        if (!trips) { if (roads.size >= MAX_ROADS) sweep(); if (roads.size >= MAX_ROADS) break; roads.set(k, trips = new Map()); }
        const had = trips.get(trip);
        if (!had || had.t <= t) trips.set(trip, { speed, t });
        n++;
      }
      return n;
    },
    // [edge, direction, middle speed km/h, number of vehicles], leaving out the asking phone itself
    list(version, exceptTrip) {
      sweep();
      const out = [];
      for (const [k, trips] of roads) {
        const [v, e, d] = k.split('|');
        if (v !== version) continue;
        const s = [...trips].filter(([id]) => id !== exceptTrip).map(([, p]) => p.speed).sort((a, b) => a - b);
        if (s.length) out.push([+e, +d, Math.round(s[s.length >> 1]), s.length]);
      }
      return out;
    },
  };
}
