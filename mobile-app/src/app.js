import { Map as GLMap, setWorkerUrl, addProtocol } from 'maplibre-gl';
import { openPack } from './pack.js'; import AREA from './area.json'; import { BOUNDS } from './style.js';
import { App as CapApp } from '@capacitor/app';
import { makeStyle, DAY, NIGHT } from './style.js';
import { addPictures, boardPicture, svg, KIND_COLOR, EVENT_ICON } from './icons.js';
import { Search } from './search.js';
import { Guide, reportsOnRoute } from './guide.js';
import { metres, bearing, turnBy } from './router.js';
import { say, short, minutes, turnText, warnText } from './words.js';
import { net, store } from './net.js';
import { phone, isApp } from './native.js';

const $ = id => document.getElementById(id), BASE = new URL('.', location.href).href, CHINTHAPALLI = { lat: 17.8705, lon: 82.3518 };
const inRegion = p => { if (!p) return false; let on = false; for (let i = 0, j = AREA.length - 1; i < AREA.length; j = i++) { const [x, y] = AREA[i], [u, v] = AREA[j]; if (y > p.lat !== v > p.lat && p.lon < (u - x) * (p.lat - y) / (v - y) + x) on = !on; } return on; };
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const FC = (f = []) => ({ type: 'FeatureCollection', features: f }), pt = (p, properties = {}) => ({ type: 'Feature', properties, geometry: { type: 'Point', coordinates: [p.lon, p.lat] } });
const set = Object.assign({ theme: 'auto', lang: 'en', voice: true, traffic: true, d3: true }, store.get('settings', {})), keep = () => store.set('settings', set);
const S = { view: 'start', me: null, follow: true, dest: null, from: null, mode: store.get('mode', 'bike'), routes: [], pick: 0, guide: null, live: [], reports: store.get('reports', []), mine: store.get('myReports', []), saved: store.get('saved', { updated: 0, home: null, work: null, places: [] }), added: store.get('added', { v: null, places: [] }), tilt: false, trip: '' };
document.querySelectorAll('i[data-i]').forEach(i => { i.innerHTML = svg(i.dataset.i); });
if (isApp) { const s = document.createElement('style'); s.textContent = ':root{--top:var(--safe-area-inset-top,env(safe-area-inset-top,0px));--bot:var(--safe-area-inset-bottom,env(safe-area-inset-bottom,0px))}'; document.head.append(s); }

// ---------- background worker with the road network ----------
const worker = new Worker('worker.js', { type: 'module' }), waiting = new Map(); let jobNo = 0;
worker.onmessage = ({ data: d }) => { const w = waiting.get(d.id); waiting.delete(d.id); d.error ? w.no(new Error(d.error)) : w.yes(d.ok); };
const ask = (job, args = {}) => new Promise((yes, no) => { waiting.set(++jobNo, { yes, no }); worker.postMessage({ id: jobNo, job, args }); });
let find = null; const roads = ask('load', { url: BASE + 'data/roads.bin' });
const ready = Promise.all([roads, fetch('data/places.json').then(r => r.json())]).then(([g, p]) => { find = new Search(p, g.villages); S.map = g.version; return g; });

// ---------- map ----------
const pack = openPack('');
addProtocol('pack', async ({ url }) => { const [z, x, y] = url.slice(7).split('/').map(Number), t = await pack.getZxy(z, x, y); return { data: t ? t.data : new ArrayBuffer(0) }; });
setWorkerUrl(BASE + 'map-worker.mjs');
const night = () => set.theme === 'night' || set.theme === 'auto' && (new Date().getHours() >= 18 || new Date().getHours() < 6);
let dark = night(); const paintBars = () => { document.body.classList.toggle('night', dark); phone.bars(dark); }; paintBars();
const style = () => makeStyle(dark ? NIGHT : DAY, BASE, { traffic: net.tomtom && set.traffic ? `${net.server}/api/tiles/{z}/{x}/{y}.png` : null });
const last = store.get('last', null), begin = inRegion(last) ? last : CHINTHAPALLI;
const map = new GLMap({ container: 'map', style: style(), center: [begin.lon, begin.lat], zoom: 14.5, minZoom: 6, maxZoom: 19, maxPitch: 65, maxBounds: [BOUNDS[0] - .5, BOUNDS[1] - .5, BOUNDS[2] + .5, BOUNDS[3] + .5], attributionControl: { compact: true }, fadeDuration: 120, pixelRatio: Math.min(devicePixelRatio, 2) });
map.touchZoomRotate.enableRotation(); window.__app = { map, S, net }; // used by the automatic tests
map.setMissingStyleImageResolver?.(async id => { if (id.startsWith('b|')) { await document.fonts.load('600 15px "Anek Telugu Variable"', 'చింత'); const b = boardPicture(id); if (!map.hasImage(id)) map.addImage(id, b.data, { pixelRatio: b.ratio }); } else await addPictures(map); });
const draw = (id, data) => { S.drawn ??= {}; S.drawn[id] = data; map.getSource(id)?.setData(data); };
map.on('style.load', () => { addPictures(map); for (const [k, d] of Object.entries(S.drawn || {})) map.getSource(k)?.setData(d); });
function repaint() { map.setStyle(style(), { diff: false }); D3.w?.night(dark); }
setInterval(() => { if (night() !== dark) { dark = night(); paintBars(); repaint(); } }, 60e3);
ready.then(g => {
  useAdded();
}).catch(e => toast('The map data could not be read: ' + e.message, 15e3));
// rivers run in the direction the water flows
let dash = 0; setInterval(() => { if (S.view === 'drive' || document.hidden || map.getZoom() < 12 || !map.getLayer('river-flow') || map.isMoving()) return; dash = (dash + 1) % 14; const a = dash / 2; map.setPaintProperty('river-flow', 'line-dasharray', a < 4 ? [a, 3, 4 - a, .001] : [.001, a - 4, 3, 7 - a]); }, 160);

// ---------- small helpers ----------
let toastT; function toast(text, ms = 3500, action, run) { const d = document.createElement('div'); d.textContent = text; if (action) { const b = document.createElement('button'); b.textContent = action; b.onclick = () => { $('toast').replaceChildren(); run(); }; d.append(b); } $('toast').replaceChildren(d); clearTimeout(toastT); toastT = setTimeout(() => $('toast').replaceChildren(), ms); }
const PAGES = { admin: 'admin', search: 'search', place: 'card', plan: 'plan', auth: 'auth', settings: 'settings' };
function show(view) {
  S.view = view; document.body.dataset.view = view; for (const [v, id] of Object.entries(PAGES)) $(id).hidden = v !== view; $('ask').hidden = true; document.activeElement?.blur();
  if (view !== 'roam') document.body.classList.remove('play'); if (view !== 'place' && view !== 'plan' && view !== 'search' && view !== 'drive') draw('pin', FC()); if (view !== 'plan' && view !== 'drive' && view !== 'search') { draw('route', FC()); draw('alts', FC()); draw('tail', FC()); }
  $('recentre').hidden = true; status();
}
function back() {
  if (!$('ask').hidden) { $('ask').hidden = true; return true; }
  if (S.view === 'drive') { askEnd(); return true; } if (S.view === 'roam') { close3(); phone.awake(false); show('home'); if (S.me) drawMe(S.me); return true; }
  if (S.view === 'search' && S.picking) { S.picking = null; show('plan'); return true; }
  if (S.view === 'plan') { S.dest && !S.quick ? openPlace(S.dest) : show('home'); return true; }
  if (S.view === 'auth' && !store.get('entered', false) || S.view === 'start' || S.view === 'home') return false;
  show('home'); return true;
}
document.addEventListener('click', e => { if (e.target.closest('[data-back]')) back(); });
if (isApp) CapApp.addListener('backButton', () => { if (!back()) CapApp.minimizeApp(); });
function sheet(html) { $('ask').innerHTML = html; $('ask').hidden = false; }
const item = (p, extra = '') => `<button data-i="${p.i ?? ''}"><span class="dot" style="background:${KIND_COLOR[p.kind] || KIND_COLOR.place}"><i>${svg(p.kind)}</i></span><span><b>${esc(p.name)}</b><small>${esc([p.te, p.area && (p.kind === 'village' ? 'near ' : 'in ') + p.area].filter(Boolean).join(' · '))}${extra}</small></span><em>${p.dist != null ? short(p.dist) : ''}</em></button>`;

// ---------- where am I ----------
let gps = {}, prevFix = null, roadT = 0;
const trail = [];
function onFix(f) {
  if (!Number.isFinite(f.lat)) return; const now = Date.now(); f.time = now; // the phone's own clock, so that late fixes do not run backwards
  if (prevFix) { const d = metres(prevFix.lat, prevFix.lon, f.lat, f.lon), dt = (now - prevFix.time) / 1000; const o = trail.find(q => now - q.time < 5200) || prevFix, dO = metres(o.lat, o.lon, f.lat, f.lon), slow = dO > Math.max(3.5, f.acc * .5) && now > o.time; /* walking is seen over a few seconds, faster travel from one fix to the next */ if (f.speed == null && dt > .3) f.speed = d > Math.max(3, f.acc * .15) ? d / dt : slow ? dO / (now - o.time) * 1000 : 0; if (f.heading == null) f.heading = d > Math.max(3, f.acc * .3) ? bearing(prevFix.lat, prevFix.lon, f.lat, f.lon) : slow ? bearing(o.lat, o.lon, f.lat, f.lon) : null; if (f.heading != null && d > Math.max(6, f.acc) && dt < 4) { const b = bearing(prevFix.lat, prevFix.lon, f.lat, f.lon); if (Math.abs((f.heading - b + 540) % 360 - 180) > 60) f.heading = b; } /* a direction against the real movement is wrong */ if (f.heading == null && (f.speed || 0) < 1) f.shown = prevFix.shown; }
  if (gps.on === false || gps.allowed === false) gps = { ...gps, on: true, allowed: true };
  f.shown = f.heading ?? f.shown ?? null; prevFix = S.me = f; trail.push(f); if (trail.length > 8) trail.shift(); if (now - (S.keptAt || 0) > 15e3) { S.keptAt = now; store.set('last', { lat: f.lat, lon: f.lon }); }
  if (S.view === 'admin') spotFix(f); if (S.view === 'roam') roamFix(f); else if (S.view === 'drive') { if (!S.sim) drive(f); } else { drawMe(f); if (S.follow && S.view === 'home') centre(!S.found); S.found = true; }
  $('here').hidden = false; $('hereSpeed').textContent = Math.round((f.speed || 0) * 3.6);
  if (S.view === 'home' && find && now - roadT > 4000) { roadT = now; const v = find.villageAt(f.lat, f.lon); ask('road', f).then(r => { $('hereName').textContent = !inRegion(f) ? 'Outside this map' : [r, v && v.d < 4000 ? (v.d < 900 ? v.name : 'near ' + v.name) : ''].filter(Boolean).join(', '); }); }
}
function drawMe(f, still) {
  const k = Math.cos(f.lat * Math.PI / 180), ring = f.acc > 15 ? [{ type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [Array.from({ length: 33 }, (_, i) => [f.lon + Math.cos(i / 16 * Math.PI) * f.acc / 111320 / k, f.lat + Math.sin(i / 16 * Math.PI) * f.acc / 110680])] } }] : [];
  draw('me', FC([...ring, pt(f, { i: still ? 'me-old' : f.shown == null ? 'me-still' : 'me', h: f.shown ?? 0 })]));
}
function centre(first) { const f = S.me; if (!f) return; if (!inRegion(f)) { if (first) toast('You are outside this map. It covers ASR district and the roads around it. Showing Chinthapalli.', 8000); return; } map.easeTo({ center: [f.lon, f.lat], ...(first && { zoom: Math.max(map.getZoom(), 15.5) }), duration: first ? 700 : 900, easing: t => t }); }
function onGps(s) { gps = { ...gps, ...s }; status(); if (S.asked && gps.allowed === false) toast('Location is not allowed, so the app cannot show where you are.', 9000, 'Settings', () => phone.settings(true)); else if (S.asked && gps.on === false) toast('Location is switched off on this phone.', 9000, 'Turn on', () => phone.settings(false)); else if (S.asked && gps.precise === false) toast('Only rough location is allowed. Directions need precise location.', 9000, 'Settings', () => phone.settings(true)); }
const startGps = () => { S.asked = true; return phone.watch(onFix, onGps); };
$('locate').onclick = async () => { S.follow = true; if (!S.me || Date.now() - S.me.time > 15e3) { await startGps(); if (!S.me) return gps.allowed !== false && gps.on !== false && toast('Looking for GPS. Stand under open sky.'); } $('locate').classList.add('on'); centre(true); };
map.on('dragstart', () => { S.follow = false; $('locate').classList.remove('on'); if (S.view === 'drive') { cam.follow = false; $('recentre').hidden = false; } });
map.on('rotate', () => { $('north').hidden = S.view === 'drive' || Math.abs(map.getBearing()) < 2; $('north').firstElementChild.style.transform = `rotate(${-map.getBearing()}deg)`; });
$('north').onclick = () => map.easeTo({ bearing: 0 }); $('tilt').onclick = () => roam();
setInterval(() => { if (S.me && Date.now() - S.me.time > 12e3) { if (S.view !== 'drive') drawMe(S.me, true); status(); } }, 5000);
function status() { const lost = S.view === 'drive' && !S.sim && S.me && Date.now() - S.me.time > 8000, off = !navigator.onLine; $('net').hidden = !(lost || off || gps.on === false); $('net').textContent = lost ? 'Waiting for GPS' : gps.on === false ? 'Location is off' : S.view === 'drive' ? 'No network, map still works' : 'No network: map and directions still work'; }
addEventListener('online', () => { status(); poll(true); }); addEventListener('offline', status);

// ---------- search ----------
const CHIPS = [['fuel', 'Petrol', ['fuel']], ['food', 'Food', ['food']], ['hospital', 'Hospital', ['hospital']], ['atm', 'ATM', ['atm', 'bank']], ['bus', 'Bus stop', ['bus']], ['pharmacy', 'Medical shop', ['pharmacy']], ['lodge', 'Lodge', ['lodge']], ['repair', 'Mechanic', ['repair']], ['police', 'Police', ['police']]];
$('chips').innerHTML = CHIPS.map((c, i) => `<button data-c="${i}"><i style="color:${dark ? 'inherit' : KIND_COLOR[c[0]]}">${svg(c[0])}</i>${c[1]}</button>`).join('');
const refPoint = () => inRegion(S.me) ? S.me : { lat: map.getCenter().lat, lon: map.getCenter().lng };
$('chips').onclick = async e => { const b = e.target.closest('button'); if (!b) return; await ready; show('search'); const c = CHIPS[b.dataset.c]; $('q').value = ''; listPlaces(find.nearby(c[2], refPoint()), `${c[1]} near ${inRegion(S.me) ? 'you' : 'the middle of the map'}`); };
function listPlaces(l, title) { S.list = l; $('results').innerHTML = (title ? `<h2>${esc(title)}</h2>` : '') + (l.length ? l.map((p, i) => item({ ...p, i }, p.phone ? ' · ' + esc(p.phone) : '')).join('') : '<p>Nothing found. Try another spelling, or press and hold the place on the map.</p>'); }
function openSearch(picking = null) { S.picking = picking; show('search'); $('q').value = ''; $('q').placeholder = picking === 'from' ? 'Start from' : 'Village, shop, temple, hospital'; history(); $('q').focus(); }
function history() { const s = S.saved, l = [...(S.picking === 'from' ? [{ name: 'My location', kind: 'place', me: true }] : []), ...(s.home ? [{ ...s.home, label: 'Home', kind: 'village' }] : []), ...(s.work ? [{ ...s.work, label: 'Work', kind: 'gov' }] : []), ...s.places, ...store.get('recent', [])], seen = new Set(); listPlaces(l.filter(p => { const k = p.me ? 'me' : p.lat + ',' + p.lon; return !seen.has(k) && seen.add(k); }).map(p => ({ ...p, name: p.label ? `${p.label}: ${p.name}` : p.name, real: p, dist: S.me && !p.me ? metres(S.me.lat, S.me.lon, p.lat, p.lon) : null })), l.length ? 'Saved and recent' : ''); if (!l.length) $('results').innerHTML = '<p>Type a place in English or Telugu. Search works without network.</p>'; }
$('openSearch').onclick = () => openSearch(); let typeT; $('q').oninput = () => { clearTimeout(typeT); typeT = setTimeout(async () => { await ready; const t = $('q').value; t.trim() ? listPlaces(find.find(t, refPoint())) : history(); }, 90); };
$('results').onclick = e => { const b = e.target.closest('button'); if (!b) return; const row = S.list[b.dataset.i], p = row.real || row; if (S.picking) { S[S.picking === 'from' ? 'from' : 'dest'] = p.me ? null : p; S.picking = null; return openPlan(); } remember(p); openPlace(p); };
const slim = p => ({ name: p.name, kind: p.kind, lat: p.lat, lon: p.lon, phone: p.phone || '', te: p.te || '', area: p.area || '' }), remember = p => store.set('recent', [slim(p), ...store.get('recent', []).filter(r => r.lat !== p.lat || r.lon !== p.lon)].slice(0, 12));

// ---------- one place ----------
const same = (a, b) => a && b && Math.abs(a.lat - b.lat) < 1e-5 && Math.abs(a.lon - b.lon) < 1e-5;
function openPlace(p) {
  S.dest = p; S.from = null; S.quick = false; show('place'); S.follow = false; draw('pin', FC([pt(p)])); const d = S.me && inRegion(S.me) ? metres(S.me.lat, S.me.lon, p.lat, p.lon) : null, s = S.saved.places.some(x => same(x, p));
  $('card').innerHTML = `<h2>${esc(p.name)}</h2>${p.te ? `<p class="te">${esc(p.te)}</p>` : ''}<p>${esc([p.area && (p.kind === 'village' ? 'near ' : 'in ') + p.area, d != null && short(d) + ' from you'].filter(Boolean).join(' · '))}</p><div class="row"><button class="main" data-a="go"><i>${svg('route')}</i>Directions</button>${p.phone ? `<a class="soft icon" href="tel:${esc(p.phone.replace(/[^\d+]/g, ''))}" aria-label="Call"><i>${svg('call')}</i></a>` : ''}<button class="soft icon" data-a="save" aria-label="${s ? 'Remove from saved' : 'Save'}" style="${s ? 'color:#b07a00' : ''}"><i>${svg('star')}</i></button></div><div class="row"><button class="soft" data-a="home"><i>${svg('home')}</i>Set as home</button><button class="soft" data-a="work"><i>${svg('work')}</i>Set as work</button></div><div class="row"><button class="soft" data-a="see"><i>${svg('eye')}</i>See this place in 3D</button></div>${net.user?.admin ? `<div class="row">${addedAt(p) ? '<button class="soft" data-a="edit">Change</button><button class="soft" data-a="remove">Remove for everyone</button>' : `<button class="soft" data-a="add"><i>${svg('plus')}</i>Add a new place here</button>`}</div>` : ''}`;
  map.easeTo({ center: [p.lon, p.lat], zoom: Math.max(map.getZoom(), 15), offset: [0, -115], duration: 700 });
}
$('card').onclick = e => { const a = e.target.closest('[data-a]')?.dataset.a, p = S.dest; if (!a) return; if (a === 'go') return openPlan(); if (a === 'see') return roam(p); if (a === 'add') return openAdd({ lat: p.lat, lon: p.lon }); if (a === 'edit') return openAdd(null, addedAt(p)); if (a === 'remove') return sheet(`<h2>Remove ${esc(p.name)}?</h2><p>It goes away for everyone.</p><div class="row"><button class="main" data-unadd="${esc(addedAt(p)?.id)}">Remove</button><button class="soft" data-close>Keep</button></div>`); const s = S.saved; if (a === 'save') s.places = s.places.some(x => same(x, p)) ? s.places.filter(x => !same(x, p)) : [slim(p), ...s.places].slice(0, 200); else { s[a] = slim(p); toast(a === 'home' ? 'Saved as home' : 'Saved as work'); } saveSaved(); openPlace(p); };
function saveSaved(send = true) { if (send) S.saved.updated = Date.now(); store.set('saved', S.saved); const s = S.saved; draw('saved', FC([...s.places.map(p => pt(p, { k: 'star' })), ...(s.home ? [pt(s.home, { k: 'home' })] : []), ...(s.work ? [pt(s.work, { k: 'work' })] : [])])); if (send && net.token) net.call('PUT', '/api/saved', { data: s, updated: s.updated }).catch(() => { S.unsaved = true; }); }
async function syncSaved(join) { if (!net.token) return; const r = await net.call('GET', '/api/saved'), a = S.saved, b = r.data; if (b && join && a.updated) { S.saved = { home: a.home || b.home, work: a.work || b.work, places: [...a.places, ...b.places.filter(x => !a.places.some(y => same(x, y)))].slice(0, 200), updated: Date.now() }; saveSaved(); } else if (b && r.updated > a.updated) { S.saved = { ...b, updated: r.updated }; saveSaved(false); } else if (a.updated > r.updated) saveSaved(); S.unsaved = false; }
// press and hold, or tap something
let hold; const dropPin = async ll => { await ready; const v = find.villageAt(ll.lat, ll.lng), r = await ask('road', { lat: ll.lat, lon: ll.lng }); openPlace({ name: r ? 'Point on ' + r : 'Point on the map', kind: 'place', lat: ll.lat, lon: ll.lng, area: v?.name || '' }); };
map.on('touchstart', e => { clearTimeout(hold); if (e.points.length === 1 && (S.view === 'home' || S.view === 'place')) hold = setTimeout(() => dropPin(e.lngLat), 600); }); for (const x of ['touchend', 'touchcancel', 'movestart', 'touchmove']) map.on(x, e => { if (x === 'touchmove' && e.originalEvent?.touches.length === 1 && !map.isMoving()) return; clearTimeout(hold); }); if (!isApp) map.on('contextmenu', e => S.view === 'home' && dropPin(e.lngLat));
map.on('click', e => {
  if (S.view !== 'home' && S.view !== 'place') return; const b = [[e.point.x - 12, e.point.y - 12], [e.point.x + 12, e.point.y + 12]], f = map.queryRenderedFeatures(b, { layers: ['reports', 'saved', 'places', 'boards', 'vill'].filter(l => map.getLayer(l)) })[0]; if (!f) { if (S.view === 'place') show('home'); return; }
  const [lon, lat] = f.geometry.coordinates, l = f.layer.id; if (l === 'reports') return openReport(f.properties); if (l === 'places' || f.properties.i != null) return openPlace(find.item(f.properties.i, S.me)); if (l === 'saved') { const p = [S.saved.home, S.saved.work, ...S.saved.places].find(x => x && metres(x.lat, x.lon, lat, lon) < 20); return p && openPlace(p); }
  const v = find.villages.filter(x => x[0] === f.properties.n).sort((a, c) => metres(lat, lon, a[2], a[3]) - metres(lat, lon, c[2], c[3]))[0]; if (v) openPlace({ name: v[0], te: v[1], kind: 'village', lat: v[2], lon: v[3] });
});

// ---------- choosing a route ----------
const MODE = { walk: 'Walk', bike: 'Bike', car: 'Car', bus: 'Bus' }, WHY = { far_start: 'The starting point is too far from any road on this map.', far_end: 'This place is too far from any road on this map.', none: 'No road was found between these two places for this way of travelling.' }; let planNo = 0;
async function openPlan(quick) {
  if (quick !== undefined) S.quick = quick; show('plan'); draw('pin', FC([pt(S.dest)])); $('steps').hidden = true; $('fromName').textContent = S.from ? S.from.name : 'My location'; $('toName').textContent = S.dest.name; const no = ++planNo; S.routes = []; S.times = {}; modes(); $('go').disabled = $('stepsBtn').disabled = $('preview').disabled = true;
  const from = S.from || S.me; if (!from) { note('Your location is not known yet. Turn on location, or tap “From” to choose where you start.'); startGps(); S.waitPlan = true; return; } S.waitPlan = false;
  if (!S.from && !inRegion(from)) return note('You are outside this map. Tap “From” to choose a starting place inside it.');
  note('Finding the way…'); await ready; const args = { from, to: S.dest, traffic: S.live, heading: !S.from && (S.me?.speed || 0) > 3 ? S.me.heading : null }, crow = metres(from.lat, from.lon, S.dest.lat, S.dest.lon);
  const r = await ask('plan', { ...args, mode: S.mode, others: 2 }); if (no !== planNo) return; if (r.error) note(WHY[r.error]); else { S.routes = r.routes; S.times[S.mode] = r.routes[0].time; pickRoute(0, true); }
  modes(); for (const m of Object.keys(MODE)) { if (m === S.mode || m === 'walk' && crow > 30e3) continue; const x = await ask('plan', { ...args, mode: m }); if (no !== planNo) return; if (x.routes) S.times[m] = x.routes[0].time; modes(); }
}
const note = t => { $('routes').innerHTML = `<div class="note">${esc(t)}</div>`; draw('route', FC()); draw('alts', FC()); };
function modes() { $('modes').innerHTML = Object.entries(MODE).map(([m, n]) => `<button role="tab" aria-selected="${m === S.mode}" data-m="${m}"><i>${svg(m)}</i>${S.times?.[m] ? minutes(S.times[m]) : n}</button>`).join(''); }
$('modes').onclick = e => { const m = e.target.closest('button')?.dataset.m; if (m) { S.mode = m; store.set('mode', m); openPlan(); } };
const line = (r, a = 0) => { const live = new Map(S.live.filter(x => x[3] >= 2).map(x => [x[0] * 2 + x[1], x[2]])), out = []; let k = 0, i = 0; while (i < r.cum.length - 2 && r.cum[i + 1] <= a) i++; let cur = null; for (; i < r.pts.length - 1; i++) { while (k < r.steps.length - 1 && r.steps[k].to <= r.cum[i] + .01) k++; const v = live.get(r.steps[k].id), t = v == null ? 0 : v < 8 || v < r.steps[k].speed * .3 ? 2 : v < r.steps[k].speed * .85 ? 1 : 0; if (!cur || cur.properties.t !== t) { cur = { type: 'Feature', properties: { t }, geometry: { type: 'LineString', coordinates: [[r.pts[i][1], r.pts[i][0]]] } }; out.push(cur); } cur.geometry.coordinates.push([r.pts[i + 1][1], r.pts[i + 1][0]]); } return FC(out); };
function pickRoute(i, fit) {
  S.pick = i; const r = S.routes[i], end = r.pts[r.pts.length - 1]; draw('route', line(r)); draw('alts', FC(S.routes.flatMap((x, j) => j === i ? [] : line(x).features))); draw('tail', FC([{ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: [[end[1], end[0]], [S.dest.lon, S.dest.lat]] } }]));
  const n = k => r.events.filter(e => e.kind === k).length, say1 = (c, w) => c ? `${c} ${w}${c > 1 ? 's' : ''}` : '';
  $('routes').innerHTML = S.routes.map((x, j) => `<button aria-pressed="${j === i}" data-r="${j}"><b>${minutes(x.time)}</b><span>${short(x.length)}</span><small>${esc(x.via.length ? 'via ' + x.via[0] : '')}</small>${j === i ? `<small>${[say1(n(10), 'village'), say1(n(5), 'bridge'), say1(n(3), 'railway crossing'), say1(n(1), 'speed bump'), say1(n(7), 'sharp bend'), say1(n(2), 'signal')].filter(Boolean).join(', ')}</small><small class="ok">Saved on this phone. Works without network.</small>` : ''}</button>`).join('') + (S.mode === 'bus' ? '<div class="note">This is the road a bus takes, with bus speed. APSRTC does not share live bus times.</div>' : '');
  $('go').disabled = !!S.from; $('stepsBtn').disabled = $('preview').disabled = false; if (S.from) $('routes').insertAdjacentHTML('beforeend', '<div class="note">To start guidance, set “From” to My location.</div>');
  if (fit) { const la = r.pts.map(p => p[0]), lo = r.pts.map(p => p[1]); map.fitBounds([[Math.min(...lo), Math.min(...la)], [Math.max(...lo), Math.max(...la)]], { padding: { top: 70, left: 40, right: 40, bottom: Math.min(innerHeight * .62, 430) }, pitch: 0, bearing: 0, duration: 700, maxZoom: 16.5 }); }
}
$('routes').onclick = e => { const b = e.target.closest('[data-r]'); if (b) pickRoute(+b.dataset.r, true); }; $('fromBtn').onclick = () => openSearch('from'); $('toBtn').onclick = () => openSearch('to');
$('stepsBtn').onclick = () => { const r = S.routes[S.pick]; if (!r) return; const s = $('steps'); s.hidden = !s.hidden; const rows = [...r.turns.map(t => ({ at: t.at, i: t.type, a: turnText(t), b: t.type === 'arrive' ? '' : t.name })), ...r.events.filter(e => [1, 3, 5, 6, 10].includes(e.kind)).map(e => ({ at: e.at, i: e.kind === 10 ? 'village' : EVENT_ICON[e.kind], a: e.kind === 10 ? e.name : warnText(e), b: e.te }))].sort((a, b) => a.at - b.at); s.innerHTML = rows.map(x => `<div class="item"><i>${svg(x.i)}</i><span><b>${esc(x.a)}</b><small>${esc(x.b)}</small></span><em>${short(x.at)}</em></div>`).join(''); };

// ---------- driving ----------
const cam = { follow: true, a: null, b: null, bearing: 0, zoom: 16.5 }; let raf = 0, frameAt = 0;
$('go').onclick = () => startDrive(S.routes[S.pick]); $('preview').onclick = () => startDrive(S.routes[S.pick], true);
function speak(list) { if (set.voice) list.forEach((t, i) => phone.speak(t, set.lang, i === 0 && list.length > 1)); }
async function startDrive(route, sim = false) {
  if (!route) return; S.sim = sim ? { at: 0, v: { walk: 6, bike: 40, car: 50, bus: 40 }[route.mode] / 3.6, last: 0 } : null; $('sim').hidden = !sim; document.body.classList.toggle('sim', sim); S.route = route; S.guide = new Guide(route, { lang: set.lang }); S.trip = crypto.randomUUID?.() || String(Math.random()).slice(2) + Date.now(); if (!sim) store.set('trip', { dest: slim(S.dest), mode: route.mode, t: Date.now() }); remember(S.dest);
  show('drive'); $('voice').innerHTML = `<i>${svg(set.voice ? 'voice' : 'mute')}</i>`; draw('alts', FC()); Object.assign(cam, { follow: true, a: null, b: null }); placeReports(); $('board').hidden = $('ahead').hidden = true;
  phone.awake(true); if (!sim) phone.start(S.dest.name, minutes(route.time)); drive3(); if (set.lang === 'te' && !await phone.hasVoice('te')) toast('This phone has no Telugu voice yet. Add it under Settings, Text-to-speech.', 8000);
  cancelAnimationFrame(raf); raf = requestAnimationFrame(frame); cam.now = null; if (sim) simFix(); else if (S.me) drive({ ...S.me, time: Date.now() }); poll(true);
}
function placeReports() { if (!S.guide) return; const r = S.route, jam = []; let endJam = -1e9; const live = new Map(S.live.filter(x => x[3] >= 2).map(x => [x[0] * 2 + x[1], x[2]])); for (const s of r.steps) if (live.get(s.id) < 8) { if (s.from - endJam > 500) jam.push({ at: s.from, kind: 'r_jam', id: 'live' + s.id, name: '' }); endJam = s.to; } S.guide.setReports([...reportsOnRoute(r, allReports()), ...jam].sort((a, b) => a.at - b.at)); marks3(); }
let busy = false;
async function reroute() {
  if (busy || S.sim) return; busy = true; const r = await ask('plan', { from: S.me, to: S.dest, mode: S.route.mode, heading: (S.me.speed || 0) > 2 ? S.me.heading : null, traffic: S.live }).catch(() => null).finally(() => { busy = false; }); if (S.view !== 'drive') return;
  if (!r?.routes) { S.guide.off = S.guide.wrong = 0; $('signText').textContent = 'No road back to the route was found here'; return; }
  const g = new Guide(r.routes[0], { lang: set.lang, quiet: true }); g.speed = S.guide.speed; g.pings = S.guide.pings; g.askedJam = S.guide.askedJam; S.route = r.routes[0]; S.guide = g; cam.a = cam.b = null; speak([say(set.lang, 'reroute')]); placeReports(); D3.w?.setRoute(S.route.pts); drive({ ...S.me, time: Date.now() });
}
let noted = 0;
function drive(f) {
  const o = S.guide.update(f), sp = Math.round(o.speed); $('speed').firstElementChild.textContent = sp; status(); if (o.say.length) speak(o.say);
  cam.a = cam.now ? { ...cam.now } : { ...o.pos, at: o.at }; cam.b = { ...o.pos, at: o.on ? o.at : null, t: performance.now(), v: o.speed / 3.6 }; cam.zoom = o.speed > 65 ? 15.3 : o.speed > 40 ? 16 : S.route.mode === 'walk' ? 17.6 : 16.8; if (o.togo < 150 && o.speed < 45) cam.zoom = Math.max(cam.zoom, 17.2);
  if (o.reroute) { $('sign').classList.add('off'); $('signDist').textContent = ''; $('signText').textContent = 'Finding a new way'; $('signIcon').innerHTML = svg('route'); $('then').hidden = true; return reroute(); }
  $('sign').classList.toggle('off', !o.on); const t = o.turn, on = o.on && o.togo > 1500 && S.route.mode !== 'walk'; $('signIcon').innerHTML = svg(on ? 'straight' : t.type, 2.2); $('signDist').textContent = o.on ? (o.togo < 20 ? 'Now' : short(o.togo)) : ''; $('signText').textContent = on ? 'Straight on' + (o.road ? ', ' + o.road : '') : o.on ? turnText(t) + (t.type !== 'arrive' && t.name ? ', ' + t.name : '') : 'Go back to the blue line'; const th = on ? t : o.then; $('then').hidden = !th; if (th) $('then').innerHTML = `Then <i>${svg(th.type)}</i> ${esc(turnText(th))}`;
  $('left').textContent = minutes(o.secs); $('left').className = o.speed < 5 && S.guide.slowSince && Date.now() - S.guide.slowSince > 60e3 ? 'jam' : ''; $('eta').textContent = `${short(o.left)} · reach ${new Date(o.eta).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' })}`;
  $('next').textContent = o.nextVillage ? `Next: ${o.nextVillage.name}${o.nextVillage.te ? ' ' + o.nextVillage.te : ''}, ${short(o.nextVillage.d)}` : o.road ? 'On ' + o.road : '';
  const b = o.board, B = $('board'); if (b) { const key = b.kind + b.name; if (B.dataset.k !== key || B.hidden) { B.dataset.k = key; B.className = b.kind === 11 ? 'out' : ''; B.children[0].textContent = b.kind === 11 ? 'Leaving' : 'స్వాగతం  Welcome to'; B.children[1].textContent = b.te || b.name; B.children[2].textContent = b.te ? b.name : ''; B.hidden = false; } } else B.hidden = true;
  const a = o.ahead, A = $('ahead'); A.hidden = !a || !!b; if (a) { A.className = [2, 4, 5].includes(a.kind) ? 'info' : ''; A.innerHTML = `<i>${svg(EVENT_ICON[a.kind] || String(a.kind).slice(2))}</i><div>${esc(warnText(a))}<span>${short(a.d)}</span></div>`; S.passing = String(a.kind).startsWith('r_') && typeof a.id === 'number' ? a : S.passing; }
  if (S.passing && S.passing.at < (o.at ?? 0) - 40) { const p = S.passing; S.passing = null; if (net.token && !S.sim && $('ask').hidden) stillThere(p); }
  if (D3.on && o.on) { const e = o.togo > 700 ? null : onLine(S.route, t.at); D3.w.setTurn(e && { ...e, type: t.type }); }
  if (o.askJam && !S.sim && $('ask').hidden) { sheet(`<h2>Are vehicles stopped here?</h2><p>Tell other drivers behind you.</p><div class="row"><button class="main" data-jam="1">Yes, traffic jam</button><button class="soft" data-close>No</button></div>`); setTimeout(() => { if ($('ask').querySelector('[data-jam]')) $('ask').hidden = true; }, 20e3); }
  if (Date.now() - noted > 10e3) { noted = Date.now(); if (!S.sim) phone.update(`${o.togo < 20 ? 'Now' : short(o.togo)}: ${turnText(t)}`, `${minutes(o.secs)} · ${short(o.left)}`); draw('route', line(S.route, o.at ?? S.guide.at)); }
  if (o.arrived) finish(true);
}
function onLine(r, at) { let lo = 0, hi = r.cum.length - 1; while (lo < hi - 1) { const m = (lo + hi) >> 1; r.cum[m] <= at ? lo = m : hi = m; } const d = r.cum[hi] - r.cum[lo], f = d ? Math.min(1, Math.max(0, (at - r.cum[lo]) / d)) : 0, a = r.pts[lo], b = r.pts[hi]; return { lat: a[0] + (b[0] - a[0]) * f, lon: a[1] + (b[1] - a[1]) * f }; }
function frame(now) { // between two GPS positions the arrow glides along the road
  if (S.view !== 'drive') return; raf = requestAnimationFrame(frame); if (S.sim) simStep(now); if (now - frameAt < (D3.on ? 8 : 30) || !cam.b) return; const dt = Math.min(.2, (now - frameAt) / 1000); frameAt = now; const a = cam.a, b = cam.b, k = Math.min(1.6, (now - b.t) / 1000), r = S.route; let p;
  if (b.at != null && a.at != null) { const at = Math.min(r.length, k <= 1 ? a.at + (b.at - a.at) * k : b.at + b.v * (k - 1)), q = onLine(r, at), q2 = onLine(r, Math.min(r.length, at + 12)); p = { ...q, at, heading: at < r.length - 13 ? bearing(q.lat, q.lon, q2.lat, q2.lon) : b.heading }; } else { const m = Math.min(1, k); p = { lat: a.lat + (b.lat - a.lat) * m, lon: a.lon + (b.lon - a.lon) * m, at: b.at, heading: b.heading }; }
  if (D3.on) { cam.now = p; cam.last = p; D3.w.pose({ lat: p.lat, lon: p.lon, heading: p.heading, v: k < 3 ? b.v : 0 }); return; }
  const still = cam.last && metres(cam.last.lat, cam.last.lon, p.lat, p.lon) < .05 && Math.abs(turnBy(cam.bearing, p.heading)) < 1 && Math.abs(map.getZoom() - cam.zoom) < .02; cam.now = p; if (still && !cam.force) return; cam.force = false; cam.last = p; cam.bearing = (cam.bearing + turnBy(cam.bearing, p.heading) * Math.min(1, dt * 3.5) + 360) % 360; draw('me', FC([pt(p, { i: 'me-go', h: p.heading })]));
  if (cam.follow && !document.hidden) map.jumpTo({ center: [p.lon, p.lat], bearing: cam.bearing, pitch: S.route.mode === 'walk' ? 40 : 56, zoom: map.getZoom() + (cam.zoom - map.getZoom()) * Math.min(1, dt * 1.5), padding: { top: innerHeight * .42, bottom: 60, left: 0, right: 0 } });
}
$('recentre').onclick = () => { cam.follow = cam.force = true; $('recentre').hidden = true; };
$('voice').onclick = () => { set.voice = !set.voice; keep(); $('voice').innerHTML = `<i>${svg(set.voice ? 'voice' : 'mute')}</i>`; if (!set.voice) phone.hush(); toast(set.voice ? 'Voice on' : 'Voice off', 1500); };
const askEnd = () => sheet(`<h2>End this trip?</h2><div class="row"><button class="main" data-end="1">End trip</button><button class="soft" data-close>Keep going</button></div>`); $('end').onclick = askEnd;
function finish(arrived) { cancelAnimationFrame(raf); close3(); const sim = S.sim; S.sim = null; $('sim').hidden = true; document.body.classList.remove('sim'); if (sim) S.guide?.takePings(); else phone.stop(); phone.awake(false); if (!sim) store.set('trip', null); sendPings(); const name = S.dest?.name; S.guide = null; cam.now = null; S.follow = true; show('home'); map.easeTo({ pitch: 0, bearing: 0, padding: { top: 0, bottom: 0, left: 0, right: 0 }, duration: 600 }); if (S.me) { drawMe(S.me); } if (arrived) sheet(`<h2>${sim ? 'Practice trip finished' : 'You have arrived'}</h2><p>${esc(name)}</p><div class="row"><button class="main" data-close>Done</button></div>`); }

// ---------- 3D ----------
const D3 = { w: null, on: false, raf: 0, last: 0 }; window.__app.D3 = D3;
async function open3(at, mode, ok) { // builds the ground at a place, then shows it; the map stays in view until then
  const no = D3.no = (D3.no || 0) + 1; $('load3').hidden = false; try { if (!D3.w) { const { World, SPEEDS } = await import(BASE + 'world.js'); D3.speeds = SPEEDS; D3.w = new World($('c3'), { base: BASE, night: dark }); D3.w.setAdded(addedAll()); } $('world').hidden = false; $('world').style.opacity = 0; D3.w.setMode(mode); D3.w.live = null; await D3.w.go(at); if (no !== D3.no || !ok()) { if (no === D3.no) close3(); return false; } }
  catch (e) { console.warn('3D', e); if (no === D3.no) { close3(); if (D3.w?.failed) D3.w = null; toast('3D could not start on this phone. The map is used instead.', 6000); } return false; } finally { if (no === D3.no) $('load3').hidden = true; }
  $('world').style.opacity = 1; D3.on = true; document.body.classList.add('d3'); $('flip').textContent = 'Map'; D3.last = performance.now(); cancelAnimationFrame(D3.raf); D3.raf = requestAnimationFrame(loop3); return true;
}
function close3() { D3.no = (D3.no || 0) + 1; D3.on = false; cancelAnimationFrame(D3.raf); $('load3').hidden = $('world').hidden = true; document.body.classList.remove('d3'); $('flip').textContent = '3D'; if (D3.w) { D3.w.live = null; D3.w.start(false); D3.w.setRoute(null); D3.w.setJams([]); D3.w.setPins([]); } }
let info3 = 0;
function loop3(now) { if (!D3.on) return; D3.raf = requestAnimationFrame(loop3); D3.w.step((now - D3.last) / 1000); D3.last = now; if (S.view === 'roam' && now - info3 > 250) { info3 = now; roamInfo(); } }
async function drive3() { // the trip in 3D
  $('flip').textContent = 'Map'; if (!set.d3) { $('flip').textContent = '3D'; return; } const r = S.route, at = S.sim || !S.me ? onLine(r, S.sim?.at || 0) : S.me, q = onLine(r, (S.sim?.at || S.guide?.at || 0) + 15), p = onLine(r, S.sim?.at || S.guide?.at || 0); if (!await open3({ lat: at.lat, lon: at.lon, heading: bearing(p.lat, p.lon, q.lat, q.lon) }, r.mode, () => S.view === 'drive')) return; D3.w.life = !!S.sim; D3.w.setRoute(S.route.pts); marks3();
}
function marks3() { if (!D3.on || !S.route) return; D3.w.setPins(allReports()); D3.w.setJams((S.guide?.extra || []).filter(e => e.kind === 'r_jam').slice(0, 5).map(e => { const a = onLine(S.route, e.at), b = onLine(S.route, e.at + 12); return { ...a, heading: bearing(a.lat, a.lon, b.lat, b.lon) }; })); }
$('flip').onclick = () => { if (D3.on || !$('load3').hidden) { set.d3 = false; keep(); close3(); cam.force = true; } else { set.d3 = true; keep(); drive3(); } };
$('cam').onclick = () => { const w = D3.w; w.view = (w.view + 1) % 3; w.camOk = false; Object.assign(w.look, { yaw: 0, pit: 0, zoom: 1 }); toast(['Behind you', 'Through your eyes', 'From above'][w.view], 1200); };
// practice trip: the same guidance, moved by the app and not by GPS. Nothing of it is sent to the server.
function simStep(now) { const s = S.sim, dt = Math.min(.2, (now - (s.last || now)) / 1000); s.last = now; if ($('load3').hidden) s.at = Math.min(S.route.length, s.at + s.v * dt); if (now - (s.fed || 0) > 1000) { s.fed = now; simFix(); } }
function simFix() { const s = S.sim, r = S.route, a = onLine(r, s.at), b = onLine(r, Math.min(r.length, s.at + 8)); drive({ ...a, acc: 4, time: Date.now(), speed: s.at >= r.length ? 0 : s.v, heading: s.at < r.length - 9 ? bearing(a.lat, a.lon, b.lat, b.lon) : null }); }
$('sim').onclick = e => { const k = e.target.closest('button')?.dataset.s, s = S.sim; if (!k || !s) return; if (k === 'skip') { s.at = Math.min(S.route.length - 5, s.at + 1000); simFix(); cam.a = { ...cam.b }; cam.now = null; } else { const l = S.route.mode === 'walk' ? [3, 6, 12, 25] : [15, 25, 40, 50, 60, 80, 100, 120], i = l.findIndex(v => v >= s.v * 3.6 - 1); s.v = l[Math.max(0, Math.min(l.length - 1, i + (k === 'fast' ? 1 : -1)))] / 3.6; toast(Math.round(s.v * 3.6) + ' km/h', 900); } };
// looking around without a destination: "Move with me" follows the real GPS, "Play" is steered by hand
async function roam(place = null) {
  if (!place && !inRegion(S.me)) { if (S.me) return toast('You are outside this map. Search a place inside it and choose “See this place in 3D”.', 8000); S.wait3 = true; toast('Looking for your location. Stand under open sky, then 3D opens by itself.', 8000); startGps(); return; }
  S.wait3 = false; const at = place || S.me; show('roam'); how(place ? 'play' : 'live', true); rides(); roamInfo(); phone.awake(true); const ok = await open3({ lat: at.lat, lon: at.lon, heading: at.heading ?? null }, S.mode, () => S.view === 'roam'); if (!ok) { phone.awake(false); if (S.view === 'roam') show('home'); return; } how(S.how, true); if (place) { const b = D3.w.board(place.name, place.lat, place.lon), q = b && D3.w.ll(b.x, b.y); D3.w.face((q || place).lat, (q || place).lon, b?.n); }
}
function rides() { $('rides').innerHTML = Object.entries(MODE).map(([m, n]) => `<button role="tab" aria-selected="${m === S.mode}" data-m="${m}"><i>${svg(m)}</i>${n}</button>`).join(''); }
$('rides').onclick = e => { const m = e.target.closest('button')?.dataset.m; if (!m) return; S.mode = m; store.set('mode', m); rides(); D3.w?.setMode(m); if (S.how === 'live' && S.me) D3.w?.follow(S.me); };
function how(h, first) { if (h === 'live' && !inRegion(S.me)) { startGps(); return toast('Your real location is not known yet, or it is outside this map.', 5000); } S.how = h; document.body.classList.toggle('play', h === 'play'); for (const b of $('how').children) b.setAttribute('aria-selected', b.dataset.h === h); const w = D3.w; if (!w || !D3.on) return; w.start(h === 'play'); w.live = null; padGo(); if (h === 'live') { if (first) w.follow(S.me); else open3({ lat: S.me.lat, lon: S.me.lon, heading: S.me.heading ?? null }, S.mode, () => S.view === 'roam').then(ok => ok && w.follow(S.me)); } }
$('how').onclick = e => { const h = e.target.closest('button')?.dataset.h; if (h && h !== S.how) how(h); };
function roamFix(f) { if (S.how === 'live' && D3.on) D3.w.follow(f); }
function roamInfo() { const w = D3.w, i = D3.on ? w.info() : null, live = S.how === 'live', old = live && S.me && Date.now() - S.me.time > 8000, v = i && find?.villageAt(i.lat, i.lon); $('speed').firstElementChild.textContent = Math.round(live ? (old ? 0 : (S.me?.speed || 0) * 3.6) : i?.speed || 0); $('roamInfo').firstElementChild.textContent = i ? [i.road, v && v.d < 4000 ? (v.d < 900 ? v.name : 'near ' + v.name) : ''].filter(Boolean).join(', ') : ''; $('roamInfo').lastElementChild.textContent = !i ? '' : old ? 'Waiting for GPS' : i.stop ? 'Something is in the way. Turn left or right.' : i.near ? `${i.near.side}: ${i.near.name}` : ''; }
const padGo = () => { const b = $('pad').querySelector('[data-p=go]'), on = !!D3.w?.play?.go; b.textContent = on ? 'Stop' : 'Go'; b.classList.toggle('on', on); };
$('pad').onclick = e => { const k = e.target.closest('button')?.dataset.p, p = D3.w?.play; if (!p) return; if (k === 'go') { p.go = !p.go; padGo(); } if (k === 'fast' || k === 'slow') { const l = D3.speeds[S.mode]; p.sp = Math.max(0, Math.min(l.length - 1, p.sp + (k === 'fast' ? 1 : -1))); toast(l[p.sp] + ' km/h', 900); } };
for (const b of $('pad').querySelectorAll('[data-p=left],[data-p=right]')) { const t = b.dataset.p === 'left' ? 1 : -1, off = () => { if (D3.w?.play) D3.w.play.turn = 0; }; b.addEventListener('pointerdown', e => { e.preventDefault(); b.setPointerCapture(e.pointerId); if (D3.w?.play) D3.w.play.turn = t; }); for (const x of ['pointerup', 'pointercancel', 'lostpointercapture']) b.addEventListener(x, off); }
addEventListener('keydown', e => { const p = D3.on && D3.w.play; if (!p || S.view !== 'roam') return; if (e.key === 'ArrowLeft') p.turn = 1; if (e.key === 'ArrowRight') p.turn = -1; if (e.key === 'ArrowUp') { p.go = true; padGo(); } if (e.key === 'ArrowDown') { p.go = false; padGo(); } }); addEventListener('keyup', e => { if (D3.w?.play && /Arrow(Left|Right)/.test(e.key)) D3.w.play.turn = 0; });
$('roamX').onclick = back;

// ---------- reports ----------
const KIND = { bump: 'Speed bump', jam: 'Vehicles stopped', accident: 'Accident', closed: 'Road closed', water: 'Water on road', animals: 'Animals', roadwork: 'Road work', damage: 'Bad road' };
const allReports = () => [...S.reports, ...S.mine.filter(m => !S.reports.some(r => r.kind === m.kind && metres(r.lat, r.lon, m.lat, m.lon) < 60))];
function drawReports() { S.mine = S.mine.filter(m => m.kind === 'bump' || Date.now() - m.t < 6 * 3600e3); store.set('myReports', S.mine); draw('reports', FC(allReports().map(r => pt(r, { k: r.kind, id: r.id, t: r.t, yes: r.yes || 0 })))); placeReports(); }
$('report').onclick = () => sheet(`<h2>What is on the road here?</h2><p>Others on this road will see it.</p><div class="kinds">${Object.entries(KIND).map(([k, n]) => `<button data-k="${k}"><span><i>${svg(k)}</i></span>${n}</button>`).join('')}</div>`);
function sendReport(kind) { const f = S.me; if (!f || Date.now() - f.time > 30e3) return toast('Your location is not known right now, so the report cannot be placed.'); const r = { kind, lat: +f.lat.toFixed(6), lon: +f.lon.toFixed(6), heading: (f.speed || 0) > 2 && f.heading != null ? Math.round(f.heading) : null }; S.mine.push({ ...r, id: 'm' + Date.now(), t: Date.now() }); drawReports(); net.later('/api/reports', r).then(() => poll(true)); toast(net.user ? (navigator.onLine && net.ok ? 'Thank you. Reported.' : 'Saved. It will be shared when there is network.') : 'Shown on your map. Add your Gmail in Settings to share it with others.'); }
const ago = t => { const m = Math.round((Date.now() - t) / 60e3); return m < 1 ? 'just now' : m < 60 ? m + ' min ago' : m < 1440 ? Math.round(m / 60) + ' h ago' : Math.round(m / 1440) + ' days ago'; };
const stillThere = p => { sheet(`<h2>${esc(warnText(p))}: still there?</h2><div class="row"><button class="main" data-vote="1" data-id="${p.id}">Yes</button><button class="soft" data-vote="0" data-id="${p.id}">No, it is gone</button></div>`); setTimeout(() => { if ($('ask').querySelector(`[data-id="${p.id}"]`)) $('ask').hidden = true; }, 12e3); };
function openReport(p) { const own = isNaN(p.id); sheet(`<h2>${esc(KIND[p.k])}</h2><p>Reported ${ago(p.t)}${p.yes ? `, confirmed by ${p.yes}` : ''}</p><div class="row">${own ? `<button class="soft" data-drop="${esc(p.id)}">Remove</button>` : `<button class="main" data-vote="1" data-id="${p.id}">Still there</button><button class="soft" data-vote="0" data-id="${p.id}">Gone</button>`}</div>`); }
$('ask').onclick = e => {
  const b = e.target.closest('button'), d = b?.dataset; if (!d) return; $('ask').hidden = true;
  if (d.unadd) removeAdded(d.unadd); else if (d.k) sendReport(d.k); else if (d.jam) sendReport('jam'); else if (d.end) finish(false); else if (d.drop) { S.mine = S.mine.filter(m => m.id !== d.drop); drawReports(); }
  else if (d.vote) { if (!net.user) return toast('Add your Gmail in Settings to confirm reports.'); net.later('/api/vote', { id: +d.id, still: d.vote === '1' }).then(() => poll(true)); if (d.vote === '0') { S.reports = S.reports.filter(r => r.id !== +d.id); drawReports(); } toast('Thank you.', 1500); }
  else if (d.resume) { const t = store.get('trip', null); if (t) { S.dest = t.dest; S.mode = t.mode; S.from = null; openPlan(true); } } else if (d.close === '' && b.dataset.forget) store.set('trip', null);
};

// ---------- live data while there is network ----------
let polling = false, failed = 0, nextPoll = 0;
function sendPings() { if (S.sim) { S.guide?.takePings(); return; } const p = S.guide?.takePings() || []; if (p.length && net.token && net.server) { const now = Date.now(); net.call('POST', '/api/traffic', { map: S.map, trip: S.trip, pings: p.map(x => [x[0], x[1], x[2], Math.round((now - x[3]) / 1000)]).filter(x => x[3] < 590) }).catch(() => {}); } }
async function poll(now) {
  if (!net.server || polling || !navigator.onLine || !now && (Date.now() < nextPoll || document.hidden && S.view !== 'drive')) return; polling = true;
  try {
    if (net.ok !== true) { const h = await net.call('GET', '/api/health', null, 70e3); if (h.tomtom !== net.tomtom) { net.tomtom = h.tomtom; repaint(); } S.synced = S.synced && !S.unsaved; }
    if (net.user && !net.token) await net.join(); if (net.token && !S.synced) { S.synced = true; await syncSaved(net.fresh); net.fresh = false; }
    await net.flush(); sendPings(); const [r, t, pl] = await Promise.all([net.call('GET', '/api/reports'), net.call('GET', `/api/traffic?map=${S.map || ''}&trip=${S.trip}`), net.call('GET', '/api/places?v=' + (S.added.v ?? '')).catch(e => { if (e.offline) throw e; return null; })]); if (pl?.places) { S.added = { v: pl.v, places: pl.places }; store.set('added', S.added); useAdded(); } S.reports = r.reports; store.set('reports', r.reports); S.live = t.roads; draw('live', set.traffic && S.map ? await ask('lines', { traffic: t.roads }) : FC()); drawReports(); failed = 0;
    if (S.guide && !S.sim && S.live.some(x => x[3] >= 2) && Date.now() - (S.checked || 0) > 120e3) { S.checked = Date.now(); faster(); }
  } catch (e) { if (e.offline) failed++; } finally { polling = false; nextPoll = Date.now() + Math.min(300e3, 20e3 * 2 ** failed); }
}
async function faster() { // traffic changed: is another way quicker now?
  const g = S.guide, args = { from: S.me, to: S.dest, mode: S.route.mode, heading: (S.me.speed || 0) > 2 ? S.me.heading : null }, q = await ask('plan', { ...args, traffic: S.live }).catch(() => null); if (!q?.routes || S.guide !== g || !g.last) return; const n = q.routes[0], live = new Map(S.live.filter(x => x[3] >= 2).map(x => [x[0] * 2 + x[1], x[2]])); let here = 0; for (const s of g.r.steps) if (s.to > g.at) { const part = (s.to - Math.max(s.from, g.at)) / Math.max(.1, s.to - s.from), v = live.get(s.id); here += (s.t1 - s.t0) * part * (v != null && v < s.speed ? s.speed / Math.max(3, v) : 1); }
  if (here - n.time > 180) toast(`Traffic ahead. Another way saves ${minutes(here - n.time)}.`, 15e3, 'Take it', () => { if (S.guide === g) reroute(); });
}
setInterval(poll, 5000); document.addEventListener('visibilitychange', () => { if (!document.hidden) { cam.force = true; poll(true); } });

// ---------- places added by an admin: everybody sees them ----------
const PLACE = { shop: 'Shop', food: 'Hotel, tiffin or food', pharmacy: 'Medical shop', hospital: 'Hospital or clinic', lodge: 'Lodge', fuel: 'Petrol bunk', bank: 'Bank', atm: 'ATM', school: 'School or college', temple: 'Temple', church: 'Church', mosque: 'Mosque', bus: 'Bus stop', rail: 'Railway station', police: 'Police', post: 'Post office', gov: 'Government office', repair: 'Mechanic', nature: 'Waterfall, hill or viewpoint', fun: 'Park or cinema', village: 'Village', place: 'Historical or other place' };
const addedAll = () => [...S.added.places, ...net.queue.filter(q => q.path === '/api/places' && !S.added.places.some(p => same(p, q.body) && p.name === q.body.name)).map(q => ({ ...q.body, id: 'q' + q.body.key }))], addedAt = p => addedAll().find(x => same(x, p) && x.name === p.name);
function useAdded() {
  if (!find) return; find.setAdded(addedAll()); const kv = find.kinds.indexOf('village');
  draw('villages', FC([...find.villages.map(v => pt({ lat: v[2], lon: v[3] }, { n: v[0], r: v[4] })), ...find.rows.slice(find.own).flatMap((r, i) => r[1] === kv ? [pt({ lat: r[2], lon: r[3] }, { n: r[0], r: 2, i: find.own + i })] : [])]));
  draw('places', FC(find.rows.flatMap((r, i) => r[1] ? [pt({ lat: r[2], lon: r[3] }, { n: r[0], k: find.kinds[r[1]], m: r[6] === 1 ? 1 : 0, i })] : []))); D3.w?.setAdded(addedAll());
}
let spot = null; // where the new place goes: { lat, lon, acc } from GPS while the person stands there, or a point chosen on the map
function openAdd(at, old = null) {
  spot = old ? { ...old, fixed: 'Its place on the map stays the same.' } : at ? { ...at, fixed: 'The point you chose on the map.' } : { me: true }; show('admin');
  $('admin').innerHTML = `<header><button class="round flat" data-back aria-label="Back"><i>${svg('back')}</i></button><h1>${old ? 'Change this place' : 'Add a place'}</h1></header><form class="form"><div class="spot"><b></b><span></span></div>
    <label>Name<input name="name" maxlength="80" autocomplete="off" required value="${esc(old?.name)}"></label><label>What is it?<select name="kind">${Object.entries(PLACE).map(([k, n]) => `<option value="${k}"${old?.kind === k ? ' selected' : ''}>${n}</option>`).join('')}</select></label>
    <label>Phone number (if you know it)<input name="phone" type="tel" maxlength="20" autocomplete="off" value="${esc(old?.phone)}"></label><label>Name in Telugu (if you like)<input name="te" maxlength="80" autocomplete="off" value="${esc(old?.te)}"></label><p class="err" role="alert"></p><button class="main">Save for everyone</button>${old || at ? '' : '<button type="button" class="link" data-map>Choose the spot on the map instead</button>'}</form>`;
  if (spot.me) { startGps(); if (S.me && Date.now() - S.me.time < 10e3) spotFix(S.me); } spotShow(); $('admin').scrollTop = 0;
}
function spotFix(f) { // several GPS positions together are better than one; after walking on, it starts again
  if (!spot?.me) return; const w = 1 / Math.max(3, f.acc || 30) ** 2; if (spot.lat == null || metres(spot.lat, spot.lon, f.lat, f.lon) > Math.max(12, (f.acc || 10) * 1.2)) Object.assign(spot, { lat: f.lat, lon: f.lon, w, acc: f.acc || 30 }); else { const t = spot.w + w; Object.assign(spot, { lat: (spot.lat * spot.w + f.lat * w) / t, lon: (spot.lon * spot.w + f.lon * w) / t, w: Math.min(t, w * 30), acc: Math.min(spot.acc, f.acc || 30) }); } spot.t = Date.now(); spotShow();
}
function spotShow() { const e = $('admin').querySelector('.spot'); if (!e) return; const none = spot.lat == null, weak = spot.me && (none || spot.acc > 25); e.classList.toggle('weak', weak); e.firstElementChild.textContent = spot.me ? 'Where you are standing now' : 'Chosen spot'; e.lastElementChild.textContent = spot.fixed || (none ? 'Looking for GPS. Stand outside, under open sky.' : `Right to about ${Math.round(spot.acc)} m.${weak ? ' Stand outside for a few seconds to make it better.' : ' Stand at the door of the shop.'}`); }
$('add').onclick = () => openAdd();
$('admin').onclick = e => { if (e.target.closest('[data-map]')) { show('home'); toast('Press and hold the exact spot on the map, then tap “Add a new place here”.', 8000); } };
$('admin').onsubmit = async e => {
  e.preventDefault(); const f = new FormData(e.target), v = k => String(f.get(k) || '').trim(), err = t => { $('admin').querySelector('.err').textContent = t; }, b = e.target.querySelector('.main'), p = { name: v('name'), kind: v('kind'), phone: v('phone'), te: v('te'), lat: +(spot.lat ?? NaN).toFixed(6), lon: +(spot.lon ?? NaN).toFixed(6) }; err('');
  if (p.name.length < 2) return err('Enter the name.'); if (p.phone && !/^\+?[\d ()-]{3,20}$/.test(p.phone)) return err('Check the phone number.'); if (spot.lat == null || spot.me && Date.now() - spot.t > 30e3) return err('Your location is not known yet. Stand outside and wait a few seconds.'); if (!inRegion(p)) return err('This place is outside the map.');
  const twin = !spot.id && addedAll().find(x => x.name.toLowerCase() === p.name.toLowerCase() && metres(x.lat, x.lon, p.lat, p.lon) < 40); if (twin) return err('This name is already on the map here.');
  if (spot.id) { b.disabled = true; try { await net.call('POST', '/api/places/edit', { id: spot.id, ...p }); S.added.places = S.added.places.map(x => x.id === spot.id ? { ...p, id: x.id } : x); poll(true); done('Changed for everyone.'); } catch (x) { b.disabled = false; err(x.message); } return; }
  net.later('/api/places', { ...p, key: (crypto.randomUUID?.() || String(Math.random()).slice(2) + Date.now()).slice(0, 40) }).then(() => poll(true)); done(navigator.onLine && net.ok && net.token ? 'Saved. Everyone will see it.' : 'Saved on this phone. Everyone will see it when there is network.');
  function done(t) { useAdded(); openPlace({ ...p, ...find?.find(p.name, p, 5).find(x => same(x, p)) }); toast(t, 5000); }
};
async function removeAdded(id) { if (id[0] === 'q') { net.queue = net.queue.filter(q => 'q' + q.body.key !== id); store.set('queue', net.queue); useAdded(); return show('home'); } try { await net.call('POST', '/api/places/remove', { id: +id }); S.added.places = S.added.places.filter(x => x.id !== +id); useAdded(); poll(true); show('home'); toast('Removed for everyone.'); } catch (x) { toast(x.message, 5000); } }
function listAdded() { show('search'); $('q').value = ''; const f = refPoint(); listPlaces(find ? find.rows.slice(find.own).map((r, i) => find.item(find.own + i, f)).sort((a, b) => a.dist - b.dist) : [], 'Places added by the admin'); if (!S.list.length) $('results').innerHTML = '<p>Nothing added yet. Stand at a shop and tap the blue + on the map.</p>'; }
net.onUser = () => document.body.classList.toggle('admin', !!net.user?.admin); net.onUser();
net.onCode = why => { if (S.view === 'home' || S.view === 'settings' || S.view === 'admin') openCode(why); };
function openCode(why) { show('auth'); $('auth').innerHTML = `<div class="hero"><b>చింతపల్లి</b><span>Chinthapalli Maps</span></div><form class="form" data-code><h1>Admin</h1><p>${esc(net.user?.email)} can change the map for everyone. Enter the admin code once on this phone.</p><label>Admin code<input name="code" type="password" autocomplete="off" autocapitalize="none" required></label><p class="err" role="alert">${/^Enter/.test(why || '') ? '' : esc(why)}</p><button class="main">Open admin</button><button type="button" class="link" data-skip>Back to the map</button></form>`; }
async function sendCode(f) { const b = f.querySelector('.main'); b.disabled = true; net.code = f.elements.code.value.trim(); net.needCode = null; if (await net.join() && net.user?.admin) { show('home'); toast('Admin is open. Tap the blue + at a shop.', 4000); poll(true); } else if (f.isConnected) { b.disabled = false; f.querySelector('.err').textContent = net.why || 'Try again.'; } }

// ---------- account ----------
function openAuth(typing = !isApp) {
  show('auth'); const first = !store.get('entered', false);
  $('auth').innerHTML = `<div class="hero"><b>చింతపల్లి</b><span>Chinthapalli Maps</span></div><form class="form"><h1>${first ? 'Welcome' : 'Your Gmail'}</h1><p>Choose your Gmail once. You stay signed in, and there is no password.</p>
    ${typing ? '<label>Gmail address<input name="email" type="email" autocomplete="email" autocapitalize="none" required></label><p class="err" role="alert"></p><button class="main">Continue</button>' : '<button type="button" class="main" data-pick>Continue with Gmail</button><button type="button" class="link" data-type>Type the Gmail address instead</button>'}<button type="button" class="link" data-skip>${first ? 'Use the map without an account' : 'Back to the map'}</button></form>`;
}
function signIn(email) { net.signIn(email); S.synced = false; enter(); toast('Signed in as ' + email); poll(true); }
$('auth').onclick = async e => { const b = e.target.closest('button'); if (!b) return; if ('skip' in b.dataset) enter(); else if ('type' in b.dataset) { openAuth(true); $('auth').querySelector('input').focus(); } else if ('pick' in b.dataset) { b.disabled = true; const m = await phone.pickAccount().catch(() => null); if (m) signIn(m.trim().toLowerCase()); else openAuth(true); } };
$('auth').onsubmit = e => { e.preventDefault(); if ('code' in e.target.dataset) return sendCode(e.target); const m = String(new FormData(e.target).get('email') || '').trim().toLowerCase(); if (/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(m)) signIn(m); else $('auth').querySelector('.err').textContent = 'Check the address. It looks like name@gmail.com.'; };
function enter() { store.set('entered', true); show('home'); startGps(); const t = store.get('trip', null); if (t && Date.now() - t.t < 4 * 3600e3) sheet(`<h2>Continue to ${esc(t.dest.name)}?</h2><p>The app closed during this trip.</p><div class="row"><button class="main" data-resume="1">Continue</button><button class="soft" data-close data-forget="1">No</button></div>`); }
const seg = (k, o) => `<div class="seg" data-k="${k}">${o.map(([v, n]) => `<button aria-pressed="${String(set[k]) === v}" data-v="${v}">${n}</button>`).join('')}</div>`;
function openSettings() {
  show('settings'); const u = net.user; $('settings').innerHTML = `<header><button class="round flat" data-back aria-label="Back"><i>${svg('back')}</i></button><h1>Settings</h1></header><div class="set">
  <section><h2>Account</h2>${u ? `<b>${esc(u.email)}</b><p>${net.token ? 'You stay signed in on this phone.' : 'You are signed in. The server will be told when it can be reached.'}</p>${u.admin ? '<p><b>Admin.</b> Stand at a shop and tap the blue + on the map to add it for everyone.</p><button class="link" data-a="added">Places added so far</button><br>' : net.needCode ? '<button class="link" data-a="code">Enter the admin code</button><br>' : ''}<button class="link" data-a="login">Use another Gmail</button><br><button class="link danger" data-a="delete">Delete my account</button>` : '<button class="link" data-a="login">Continue with Gmail</button><p>Then you can share road reports, and your saved places come back if you install the app again on this phone.</p>'}</section>
  <section><h2>Voice language</h2>${seg('lang', [['en', 'English'], ['te', 'తెలుగు']])}</section><section><h2>Map colours</h2>${seg('theme', [['auto', 'By time'], ['day', 'Day'], ['night', 'Night']])}</section><section><h2>Live traffic lines</h2>${seg('traffic', [['true', 'Show'], ['false', 'Hide']])}<p>${!net.server ? 'Live traffic starts when the server is connected.' : net.ok ? 'Connected. Traffic comes from other people using this app' + (net.tomtom ? ' and from TomTom.' : '. A road is coloured when at least two vehicles report it.') : 'The server cannot be reached right now.'} While you navigate signed in, your road speeds are shared without your name.</p></section>
  <section><h2>View while travelling</h2>${seg('d3', [['true', '3D'], ['false', 'Map']])}<p>In 3D every house stands where it really is. Heights are measured in Chinthapalli and estimated elsewhere. Vehicles and people in Play and on a practice trip are only scenery. On a real trip the only other vehicles you see are jams reported by other users.</p></section><section><h2>About this map</h2><p>Stored on this phone: every road of ASR district (Paderu, Araku, Chinthapalli and all its mandals) and about 17 km around it, with Narsipatnam, Madugula, S. Kota and Salur. It needs no network.</p><p>Village boards stand where the houses of a village begin, worked out from building maps, so a board can be some metres off. Speed bumps, bridges and signals are the ones mapped so far: use the yellow button to add missing ones.</p><p>Map data © OpenStreetMap contributors (ODbL). Tiles by Protomaps. Buildings and places: Overture Maps Foundation, Google Open Buildings (CC BY 4.0). Relief: AWS Terrain Tiles. Ground colours in 3D: contains modified Copernicus Sentinel data 2026. People in 3D: MakeHuman (CC0). Some public places: PMGSY, Government of India (GODL).</p></section></div>`;
}
$('account').onclick = openSettings;
$('settings').onclick = async e => {
  const b = e.target.closest('button'), k = b?.closest('.seg')?.dataset.k; if (k) { set[k] = k === 'traffic' || k === 'd3' ? b.dataset.v === 'true' : b.dataset.v; keep(); if (k === 'theme') { dark = night(); paintBars(); } if (k === 'theme' || k === 'traffic') repaint(); if (k === 'traffic') { draw('live', FC()); poll(true); } const y = $('settings').scrollTop; openSettings(); $('settings').scrollTop = y; return; }
  const a = b?.dataset.a; if (a === 'login') openAuth(); else if (a === 'added') listAdded(); else if (a === 'code') openCode(net.needCode); else if (a === 'delete') b.outerHTML = '<div class="del"><p>This removes your account and saved places from the server. The map on this phone stays.</p><button class="link danger" data-a="gone">Delete for ever</button></div>';
  else if (a === 'gone') { b.disabled = true; try { if (net.server && (net.token || await net.join())) await net.call('POST', '/api/me/delete', {}); else if (net.server) throw new Error('The server cannot be reached. Try again when there is network.'); net.signIn(null); openSettings(); toast('Your account is deleted.'); } catch (x) { b.disabled = false; toast(x.message); } }
};

// ---------- go ----------
saveSaved(false); drawReports(); if (store.get('entered', false)) enter(); else openAuth(); poll(true);
setInterval(() => { if (S.waitPlan && S.me && S.view === 'plan') openPlan(); if (S.wait3 && S.view === 'home' && inRegion(S.me)) roam(); }, 1000);
