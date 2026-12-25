// Chinthapalli Maps backend: accounts, saved places, road reports and live traffic.
import http from 'node:http';
import crypto from 'node:crypto';
import { pathToFileURL } from 'node:url';
import { openDb } from './db.js';
import { trafficStore } from './traffic.js';

// How long each kind of report stays on the map, in minutes. null = stays until people vote it away.
export const KINDS = { bump: null, jam: 45, accident: 120, closed: 24 * 60, water: 12 * 60, animals: 60, roadwork: 7 * 24 * 60, damage: 30 * 24 * 60 };
// What an admin can put on the map
export const PLACE_KINDS = ['shop', 'food', 'lodge', 'fuel', 'hospital', 'pharmacy', 'bank', 'atm', 'school', 'temple', 'church', 'mosque', 'bus', 'rail', 'police', 'post', 'gov', 'nature', 'repair', 'fun', 'place', 'village'];
const REGION = { w: 81.3, s: 17.0, e: 83.9, n: 18.9 };

class Refuse extends Error { constructor(status, message, more = {}) { super(message); this.status = status; this.more = more; } }
const sha = s => crypto.createHash('sha256').update(s).digest('hex');

// The Gmail (or other email) address of a person
export function cleanEmail(s) {
  s = typeof s === 'string' ? s.trim().toLowerCase() : '';
  return s.length <= 120 && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(s) ? s : null;
}

const line = (s, max) => typeof s === 'string' ? s.replace(/[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]/gu, c => c === '\u200c' || c === '\u200d' ? c : ' ').replace(/\s+/g, ' ').trim().slice(0, max) : ''; // (the two joiners are needed in Telugu)
// A shop or other place typed by an admin
export function cleanPlace(b) {
  const name = line(b.name, 80), te = line(b.te, 80), phone = line(b.phone, 20), lat = Number(b.lat), lon = Number(b.lon);
  if (name.length < 2) throw new Refuse(400, 'Enter the name.');
  if (typeof b.kind !== 'string' || !PLACE_KINDS.includes(b.kind)) throw new Refuse(400, 'Choose what kind of place it is.');
  if (phone && !/^\+?[\d ()-]{3,20}$/.test(phone)) throw new Refuse(400, 'Check the phone number.');
  if (!(lat >= REGION.s && lat <= REGION.n && lon >= REGION.w && lon <= REGION.e)) throw new Refuse(400, 'This place is outside the map.');
  return { name, kind: b.kind, te, phone, lat: +lat.toFixed(6), lon: +lon.toFixed(6) };
}

function limiter(max, ms) {
  const m = new Map();
  return {
    full(k) { const e = m.get(k); return !!e && e.until > Date.now() && e.n >= max; },
    hit(k) {
      if (m.size > 10000) for (const [x, e] of m) if (e.until <= Date.now()) m.delete(x);
      const e = m.get(k);
      if (e && e.until > Date.now()) e.n++; else m.set(k, { n: 1, until: Date.now() + ms });
    },
    clear(k) { m.delete(k); },
  };
}

// adminEmails + adminCode: these people may add places for everybody. The email alone is not enough, because anyone can type it:
// each phone must also give the secret code once. Without a code on the server nobody is an admin.
export async function createApp({ db, tomtomKey = '', fetchTile = fetch, adminEmails = 'admin@example.com', adminCode = '' }) {
  const admins = new Set(String(adminEmails).split(',').map(cleanEmail).filter(Boolean)), adminKey = String(adminCode).trim().length >= 6 ? sha('admin:' + String(adminCode).trim()) : null, wrongCodes = limiter(10, 60 * 60e3), wrongAll = limiter(100, 60 * 60e3);
  const traffic = trafficStore();
  const entries = limiter(300, 60 * 60e3) /* many phones share one address on mobile networks */, reportsBy = limiter(60, 60 * 60e3), tilesBy = limiter(3000, 60 * 60e3);
  const tiles = new Map();

  async function session(userId, device, admin = null) {
    const token = crypto.randomBytes(32).toString('base64url');
    await db.addSession(sha(token), userId, device, admin);
    return token;
  }
  async function who(req) {
    const token = /^Bearer (.+)$/.exec(req.headers.authorization || '')?.[1];
    const u = token ? await db.userBySession(sha(token)) : null;
    if (!u) throw new Refuse(401, 'Please sign in again.');
    return { ...u, token, admin: !!adminKey && u.admin === adminKey && admins.has(u.email) }; // a changed code ends every old admin
  }
  async function admin(req) { const u = await who(req); if (!u.admin) throw new Refuse(403, 'Only an admin can change places.', { admin: true }); return u; }
  const pub = u => ({ email: u.email, ...(u.admin && { admin: true }) });

  const routes = {
    'GET /': () => ({ ok: true, service: 'Chinthapalli Maps backend' }),
    'GET /api/health': async () => { await db.ping(); return { ok: true, tomtom: !!tomtomKey }; },

    // One step for new and returning people: the email is the account, and there is no password. Nobody checks that the
    // email is really theirs, so entering one gives nothing private: saved places belong to the phone that saved them
    // ("device" is a secret number of the phone that stays the same when the app is installed again).
    'POST /api/enter': async ({ body, ip }) => {
      const email = cleanEmail(body.email), device = String(body.device ?? '');
      if (!email) throw new Refuse(400, 'Enter an email address.');
      if (!/^[0-9a-f]{64}$/.test(device)) throw new Refuse(400, 'Bad phone id.');
      if (entries.full(ip)) throw new Refuse(429, 'Too many sign-ins from this network. Try again in an hour.');
      entries.hit(ip);
      let key = null;
      if (admins.has(email)) {
        if (!adminKey) throw new Refuse(403, 'Admin is not set up yet. Add ADMIN_CODE (at least 6 characters) on the server.', { admin: true });
        const code = typeof body.code === 'string' ? body.code.trim() : '';
        if (!code) throw new Refuse(403, 'Enter the admin code.', { admin: true });
        if (wrongCodes.full(ip) || wrongAll.full('all')) throw new Refuse(429, 'Too many wrong codes. Try again in an hour.', { admin: true });
        if (!crypto.timingSafeEqual(Buffer.from(sha('admin:' + code)), Buffer.from(adminKey))) { wrongCodes.hit(ip); wrongAll.hit('all'); throw new Refuse(403, 'This code is not right.', { admin: true }); }
        key = adminKey;
      }
      const u = await db.enter(email);
      return { token: await session(u._id, device, key), user: pub({ ...u, admin: !!key }) };
    },
    'POST /api/logout': async ({ req }) => { const u = await who(req); await db.endSession(sha(u.token)); return { ok: true }; },
    'GET /api/me': async ({ req }) => ({ user: pub(await who(req)) }),
    // Removes what this phone stored. The account itself goes when no other phone uses it.
    'POST /api/me/delete': async ({ req }) => { const u = await who(req); await db.removePhone(u._id, u.device); return { ok: true }; },

    'GET /api/saved': async ({ req }) => { const u = await who(req); return db.getSaved(u._id, u.device); },
    'PUT /api/saved': async ({ req, body }) => {
      const u = await who(req), t = Number(body.updated);
      if (!body.data || typeof body.data !== 'object' || !Number.isSafeInteger(t) || t < 0) throw new Refuse(400, 'Bad saved places.');
      await db.putSaved(u._id, u.device, body.data, Math.min(t, Date.now() + 60e3));
      return { ok: true };
    },

    'GET /api/reports': async () => ({ reports: await db.listReports() }),
    'POST /api/reports': async ({ req, body }) => {
      const u = await who(req), { kind } = body, lat = Number(body.lat), lon = Number(body.lon), h = Number.isFinite(body.heading) ? ((Math.round(body.heading) % 360) + 360) % 360 : null;
      if (typeof kind !== 'string' || !Object.hasOwn(KINDS, kind)) throw new Refuse(400, 'Unknown kind of report.');
      if (!(lat > 6 && lat < 38 && lon > 68 && lon < 98)) throw new Refuse(400, 'Bad location.');
      if (reportsBy.full(u.device)) throw new Refuse(429, 'Too many reports. Try again later.');
      reportsBy.hit(u.device);
      // a report made without network arrives late: it ages from when it was made
      const ago = Math.max(0, Math.min(Number(body.ago) || 0, 30 * 86400)), mins = KINDS[kind];
      if (mins !== null && ago >= mins * 60) return { id: null, expired: true };
      return db.addReport({ kind, lat, lon, heading: h, userId: u._id, ago, minutes: mins });
    },
    'POST /api/vote': async ({ req, body }) => {
      const u = await who(req), id = Number(body.id);
      if (!Number.isSafeInteger(id) || typeof body.still !== 'boolean') throw new Refuse(400, 'Bad vote.');
      if (!await db.vote(id, u._id, body.still)) throw new Refuse(404, 'This report is already gone.');
      return { ok: true };
    },

    // Shops and other places added by an admin. Everybody gets them; the list is sent again only when something changed (v).
    'GET /api/places': async ({ url }) => { const v = await db.placesVersion(); return url.searchParams.get('v') === String(v) ? { v, same: true } : { v, places: await db.listPlaces() }; },
    'POST /api/places': async ({ req, body }) => {
      await admin(req); const p = cleanPlace(body), key = String(body.key ?? '');
      if (!/^[\w-]{8,40}$/.test(key)) throw new Refuse(400, 'Bad request.'); // the phone may send the same shop twice when the network drops: it is stored once
      return { id: await db.addPlace(p, key) };
    },
    'POST /api/places/edit': async ({ req, body }) => {
      await admin(req); const id = Number(body.id); if (!Number.isSafeInteger(id)) throw new Refuse(400, 'Bad request.');
      if (!await db.editPlace(id, cleanPlace(body))) throw new Refuse(404, 'This place is already gone.');
      return { ok: true };
    },
    'POST /api/places/remove': async ({ req, body }) => {
      await admin(req); const id = Number(body.id); if (!Number.isSafeInteger(id)) throw new Refuse(400, 'Bad request.');
      await db.removePlace(id); return { ok: true };
    },

    'POST /api/traffic': async ({ req, body }) => {
      await who(req); // only people with an account can send speeds; the account is not stored with them
      const v = String(body.map ?? ''), trip = String(body.trip ?? '');
      if (!/^[\w.-]{1,40}$/.test(v) || !/^[\w-]{8,40}$/.test(trip) || !Array.isArray(body.pings)) throw new Refuse(400, 'Bad traffic data.');
      return { n: traffic.add(v, trip, body.pings.slice(0, 300)) };
    },
    'GET /api/traffic': ({ url }) => ({ t: Date.now(), roads: traffic.list(url.searchParams.get('map') || '', url.searchParams.get('trip') || '') }),
  };

  async function tile(z, x, y, ip) {
    if (!tomtomKey) throw new Refuse(404, 'No traffic service is set up.');
    const n = 2 ** z, lon = v => v / n * 360 - 180, lat = v => Math.atan(Math.sinh(Math.PI * (1 - 2 * v / n))) * 180 / Math.PI;
    if (z < 6 || z > 18 || x >= n || y >= n || lon(x + 1) < REGION.w || lon(x) > REGION.e || lat(y) < REGION.s || lat(y + 1) > REGION.n) throw new Refuse(404, 'Outside the map.');
    const k = `${z}/${x}/${y}`, had = tiles.get(k);
    if (had && had.t > Date.now() - 60e3) return had.data;
    if (tilesBy.full(ip)) throw new Refuse(429, 'Too many requests.');
    tilesBy.hit(ip);
    const r = await fetchTile(`https://api.tomtom.com/traffic/map/4/tile/flow/relative0/${k}.png?tileSize=256&key=${encodeURIComponent(tomtomKey)}`, { signal: AbortSignal.timeout(8000) });
    if (!r.ok) { console.error('traffic service answered', r.status); throw new Refuse(502, 'The traffic service did not answer.'); }
    const data = Buffer.from(await r.arrayBuffer());
    if (tiles.size > 600) tiles.delete(tiles.keys().next().value);
    tiles.delete(k); tiles.set(k, { t: Date.now(), data });
    return data;
  }

  async function readBody(req) {
    let s = '', n = 0;
    req.setEncoding('utf8');
    for await (const c of req) { n += Buffer.byteLength(c); if (n > 200e3) throw new Refuse(413, 'Too much data.'); s += c; }
    let b;
    try { b = JSON.parse(s || '{}'); } catch { throw new Refuse(400, 'Bad request.'); }
    if (!b || typeof b !== 'object' || Array.isArray(b)) throw new Refuse(400, 'Bad request.');
    return b;
  }

  return http.createServer(async (req, res) => {
    // The app signs in with a token header, never cookies, so any origin may ask.
    const head = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Authorization, Content-Type', 'Access-Control-Allow-Methods': 'GET, POST, PUT', 'Access-Control-Max-Age': '86400', 'X-Content-Type-Options': 'nosniff', 'Cache-Control': 'no-store' };
    try {
      if (req.method === 'OPTIONS') { res.writeHead(204, head); return res.end(); }
      const url = new URL(req.url, 'http://x'), ip = String(req.headers['x-forwarded-for'] || req.socket.remoteAddress).split(',')[0].trim();
      const t = /^\/api\/tiles\/(\d{1,2})\/(\d{1,7})\/(\d{1,7})\.png$/.exec(url.pathname);
      if (t && req.method === 'GET') {
        const png = await tile(+t[1], +t[2], +t[3], ip);
        res.writeHead(200, { ...head, 'Content-Type': 'image/png', 'Cache-Control': 'public, max-age=60' });
        return res.end(png);
      }
      const h = routes[`${req.method} ${url.pathname}`];
      if (!h) throw new Refuse(404, 'Not found.');
      const out = await h({ req, url, ip, body: req.method === 'GET' ? {} : await readBody(req) });
      res.writeHead(200, { ...head, 'Content-Type': 'application/json' });
      res.end(JSON.stringify(out));
    } catch (e) {
      if (!(e instanceof Refuse)) console.error(req.method, req.url.split('?')[0], e);
      if (res.headersSent) return res.destroy();
      res.writeHead(e instanceof Refuse ? e.status : 500, { ...head, 'Content-Type': 'application/json' });
      res.end(JSON.stringify(e instanceof Refuse ? { error: e.message, ...e.more } : { error: 'Something went wrong on the server. Try again.' }));
    }
  });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const local = process.argv.includes('--local');
  const db = await openDb({ uri: process.env.MONGODB_URI, local });
  const app = await createApp({ db, tomtomKey: process.env.TOMTOM_KEY, adminEmails: process.env.ADMIN_EMAILS || undefined, adminCode: process.env.ADMIN_CODE });
  const port = Number(process.env.PORT) || 8787;
  app.listen(port, () => console.log(`Chinthapalli Maps backend on port ${port}`));
  for (const s of ['SIGTERM', 'SIGINT']) process.on(s, () => { app.close(() => db.close().then(() => process.exit(0))); app.closeAllConnections?.(); });
}
