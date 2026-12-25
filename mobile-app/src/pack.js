// The stored map: one PMTiles archive cut in 1 MB pieces, because parts of a file cannot be read inside an app.
import { PMTiles } from 'pmtiles';
export function openPack(base) {
  const pieces = new Map(), piece = i => { let p = pieces.get(i); if (p) pieces.delete(i); else p = fetch(`${base}data/map/${i}.bin`).then(r => { if (!r.ok) throw new Error('map piece ' + i); return r.arrayBuffer(); }); pieces.set(i, p); p.catch(() => pieces.delete(i)); if (pieces.size > 24) pieces.delete(pieces.keys().next().value); return p; };
  return new PMTiles({ getKey: () => 'region', async getBytes(offset, length) { const M = 1 << 20, a = Math.floor(offset / M), b = Math.floor((offset + length - 1) / M), parts = await Promise.all(Array.from({ length: b - a + 1 }, (_, i) => piece(a + i))), all = new Uint8Array(length); let at = 0; parts.forEach((p, i) => { const from = i ? 0 : offset - a * M, chunk = new Uint8Array(p).subarray(from, from + length - at); all.set(chunk, at); at += chunk.length; }); return { data: all.slice(0, at).buffer }; } });
}
