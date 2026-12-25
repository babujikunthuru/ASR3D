// node build.mjs -> www/ (everything the app needs, ready for `cap sync`)
import { build } from 'esbuild'; import fs from 'node:fs'; import path from 'node:path';
const SERVER = process.env.SERVER_URL ?? (JSON.parse(fs.readFileSync('server.json', 'utf8')).url || ''), out = 'www', nm = 'node_modules/';
if (process.argv.includes('--all') || !fs.existsSync(out + '/data/map')) {
  fs.rmSync(out, { recursive: true, force: true }); fs.cpSync('static', out, { recursive: true, filter: s => !s.endsWith('region.pmtiles') });
  const f = fs.readFileSync('static/region.pmtiles'), size = 1 << 20; fs.mkdirSync(out + '/data/map', { recursive: true }); // 1 MB pieces: phones cannot read parts of a file inside an app
  for (let i = 0; i * size < f.length; i++) fs.writeFileSync(path.join(out, 'data/map', i + '.bin'), f.subarray(i * size, (i + 1) * size));
  fs.copyFileSync(nm + 'maplibre-gl/dist/maplibre-gl.css', out + '/maplibre-gl.css'); fs.copyFileSync(nm + 'maplibre-gl/dist/maplibre-gl-worker.mjs', out + '/map-worker.mjs'); fs.copyFileSync(nm + 'maplibre-gl/dist/maplibre-gl-shared.mjs', out + '/maplibre-gl-shared.mjs');
  for (const [a, b] of [['latin', 'latin'], ['telugu', 'telugu']]) fs.copyFileSync(`${nm}@fontsource-variable/anek-telugu/files/anek-telugu-${a}-wght-normal.woff2`, `${out}/fonts/anek-${b}.woff2`);
}
fs.copyFileSync('src/index.html', out + '/index.html'); fs.copyFileSync('src/app.css', out + '/app.css');
await build({ entryPoints: { app: 'src/app.js', worker: 'src/worker.js', world: 'src/world/world.js', 'world-worker': 'src/world/build-worker.js' }, outdir: out, bundle: true, minify: true, format: 'esm', target: 'es2022', charset: 'utf8', legalComments: 'none', define: { __SERVER__: JSON.stringify(SERVER) } });
const total = d => fs.readdirSync(d, { withFileTypes: true }).reduce((n, e) => n + (e.isDirectory() ? total(path.join(d, e.name)) : fs.statSync(path.join(d, e.name)).size), 0);
console.log('www ready:', (total(out) / 1e6).toFixed(0), 'MB, server:', SERVER || '(not set: typed in the app)');
