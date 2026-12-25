// Takes the two detailed towns of the browser map into the app.  node towns.mjs  ->  static/town/{name}.json + .jpg
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { pathToFileURL } from 'node:url';
const here = path.dirname(new URL(import.meta.url).pathname.slice(process.platform === 'win32' ? 1 : 0)), out = here + '/../static/town'; fs.mkdirSync(out, { recursive: true });
const tmp = fs.mkdtempSync(os.tmpdir() + '/town-'), bin = (s, T) => { const b = Buffer.from(s, 'base64'); return new T(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)); };
for (const id of ['chinthapalli', 'paderu']) {
  fs.copyFileSync(`${here}/../../web/src/data_${id}.js`, `${tmp}/${id}.mjs`); const { M, B } = await import(pathToFileURL(`${tmp}/${id}.mjs`).href), xy = bin(B.bxy, Uint16Array), n = bin(B.bn, Uint8Array), f = bin(B.bf, Uint8Array), m = bin(B.bm, Uint32Array), sch = bin(B.bk, Uint8Array); let k = 0;
  const b = [...n].map((c, i) => { const p = []; for (let j = 0; j < c; j++, k++) p.push(Math.round(xy[k * 2] / M.sc * 10 + M.X0 * 10), Math.round(xy[k * 2 + 1] / M.sc * 10 + M.Y0 * 10)); return [f[i], m[i], sch[i], ...p]; });
  const T = bin(B.txy, Uint16Array), tk = bin(B.tk, Uint8Array), ts = bin(B.ts, Uint8Array), trees = []; for (let i = 0; i < tk.length; i++) trees.push(Math.round(T[i * 2] / M.sc + M.X0), Math.round(T[i * 2 + 1] / M.sc + M.Y0), tk[i] === 3 && i % 3 ? i % 2 : tk[i], ts[i]);
  const e = [M.X0, M.Y0, M.X0 + (M.nx - 1) * M.g, M.Y0 + (M.ny - 1) * M.g], box = [M.lon0 + e[0] / M.kx, M.lat0 + e[1] / M.ky, M.lon0 + e[2] / M.kx, M.lat0 + e[3] / M.ky];
  const shops = M.shops.filter(s => !s.far && s.k !== 'village').map(s => ({ n: s.n, k: s.k, c: s.c, s: s.sign && { o: s.sign.o, n: s.sign.n, w: s.sign.w, lv: s.sign.lv, b: s.sign.b } }));
  fs.writeFileSync(`${out}/${id}.json`, JSON.stringify({ lat0: M.lat0, lon0: M.lon0, kx: M.kx, ky: M.ky, box, bb: M.bb, b, shops, trees })); fs.writeFileSync(`${out}/${id}.jpg`, Buffer.from(B.sat.split(',')[1], 'base64')); console.log(id, b.length, 'buildings', shops.length, 'shops', tk.length, 'trees', (fs.statSync(`${out}/${id}.json`).size / 1e6).toFixed(2), 'MB +', (fs.statSync(`${out}/${id}.jpg`).size / 1e3).toFixed(0), 'KB', box);
}
fs.rmSync(tmp, { recursive: true });
