import test, { before, after } from 'node:test';
import assert from 'node:assert/strict';
import { openDb } from '../src/db.js';
import { createApp, cleanEmail } from '../src/server.js';
import { trafficStore } from '../src/traffic.js';

let app, db, base, tileCalls = 0;
before(async () => {
  db = await openDb({ local: true });
  app = await createApp({ db, tomtomKey: 'k', adminCode: 'secret-77', fetchTile: async () => { tileCalls++; return new Response(new Uint8Array([1, 2, 3])); } });
  await new Promise(r => app.listen(0, r)); base = `http://localhost:${app.address().port}`;
});
after(async () => { app.close(); app.closeAllConnections(); await db.close(); });
const call = async (method, path, body, token) => {
  const r = await fetch(base + path, { method, headers: { 'Content-Type': 'application/json', ...(token && { Authorization: `Bearer ${token}` }) }, body: body && JSON.stringify(body) });
  return { status: r.status, ...(await r.json()) };
};
const dev = n => String(n).padStart(64, '0'); let phones = 0;
const join = async (who, device = dev(++phones)) => (await call('POST', '/api/enter', { email: who + '@gmail.com', device })).token;

test('email addresses', () => {
  assert.equal(cleanEmail(' A.B@Gmail.com '), 'a.b@gmail.com'); for (const bad of ['', 'ravi', 'a@b', 'a b@c.in', null, { $gt: '' }, 'x'.repeat(120) + '@b.in']) assert.equal(cleanEmail(bad), null);
});
test('an email is enough, the first time and every time', async () => {
  assert.equal((await call('POST', '/api/enter', { email: 'ravi', device: dev(900) })).status, 400); assert.equal((await call('POST', '/api/enter', { email: 'ravi@gmail.com', device: 'x' })).status, 400);
  const a = await call('POST', '/api/enter', { email: 'Ravi@gmail.com', device: dev(900) }); assert.equal(a.status, 200); assert.deepEqual(a.user, { email: 'ravi@gmail.com' });
  await call('PUT', '/api/saved', { data: { home: 1 }, updated: 5 }, a.token);
  const again = await call('POST', '/api/enter', { email: 'ravi@gmail.com', device: dev(900) }); // the app was installed again
  assert.deepEqual((await call('GET', '/api/saved', null, again.token)).data, { home: 1 }, 'saved places are back'); assert.equal(await db.raw.collection('users').countDocuments({ email: 'ravi@gmail.com' }), 1); assert.equal((await call('GET', '/api/me', null, a.token)).status, 401, 'one sign-in per phone');
  const other = await call('POST', '/api/enter', { email: 'ravi@gmail.com', device: dev(901) }); // somebody else types this email
  assert.equal((await call('GET', '/api/saved', null, other.token)).data, null, 'nothing private on another phone'); await call('PUT', '/api/saved', { data: { home: 2 }, updated: 9 }, other.token);
  assert.equal((await call('POST', '/api/me/delete', {}, other.token)).status, 200); assert.equal((await call('GET', '/api/me', null, again.token)).user.email, 'ravi@gmail.com', 'another phone cannot remove the account'); assert.deepEqual((await call('GET', '/api/saved', null, again.token)).data, { home: 1 });
});
test('a sign-in never ends by itself', async () => {
  const a = await join('old'); await db.raw.collection('sessions').updateMany({}, { $set: { lastSeen: new Date(Date.now() - 3 * 365 * 86400e3) } }); assert.equal((await call('GET', '/api/me', null, a)).status, 200);
  assert.ok((await db.raw.collection('sessions').indexes()).every(x => x.expireAfterSeconds === undefined));
});
test('saved places: newest wins, private to each account', async () => {
  const a = await join('9000000003'), b = await join('9000000004');
  assert.equal((await call('PUT', '/api/saved', { data: { places: [1] }, updated: 200 }, a)).status, 200);
  await call('PUT', '/api/saved', { data: { places: [2] }, updated: 100 }, a);
  assert.deepEqual((await call('GET', '/api/saved', null, a)).data, { places: [1] });
  assert.equal((await call('GET', '/api/saved', null, b)).data, null);
  assert.equal((await call('GET', '/api/saved')).status, 401);
});
test('reports: shared, merged, voted away, expired', async () => {
  const a = await join('9000000005'), b = await join('9000000006'), c = await join('9000000007'), at = { lat: 17.87, lon: 82.35 };
  assert.equal((await call('POST', '/api/reports', { kind: 'bump', ...at })).status, 401);
  assert.equal((await call('POST', '/api/reports', { kind: 'constructor', ...at }, a)).status, 400);
  const r = await call('POST', '/api/reports', { kind: 'bump', ...at, heading: -90 }, a);
  const seen = async () => (await call('GET', '/api/reports')).reports;
  assert.equal((await seen())[0].heading, 270); assert.ok(!('user_id' in (await seen())[0]));
  const again = await call('POST', '/api/reports', { kind: 'bump', lat: 17.8701, lon: 82.35 }, b);
  assert.deepEqual([again.id, again.merged], [r.id, true]); assert.equal((await seen())[0].yes, 1);
  for (const t of [b, c, a]) await call('POST', '/api/vote', { id: r.id, still: false }, t);
  assert.equal((await seen()).length, 0, 'three people said it is gone');
  assert.equal((await call('POST', '/api/reports', { kind: 'jam', ...at, ago: 3600 }, a)).expired, true);
  const j = await call('POST', '/api/reports', { kind: 'jam', ...at, ago: 60 }, a);
  assert.equal((await seen())[0].id, j.id);
  await db.raw.collection('reports').updateOne({ _id: j.id }, { $set: { expires: new Date(Date.now() - 1000) } });
  assert.equal((await seen()).length, 0);
});
test('traffic: middle speed of other phones, forgotten after ten minutes', () => {
  let t = 1e12; const s = trafficStore(() => t);
  s.add('m1', 'trip-aaaa', [[5, 0, 10, 0]]); s.add('m1', 'trip-bbbb', [[5, 0, 20, 0], [-1, 0, 5, 0], [6, 2, 5, 0], 'x', [7, 0, 500, 0]]); s.add('m1', 'trip-cccc', [[5, 0, 90, 0]]);
  assert.deepEqual(s.list('m1', ''), [[5, 0, 20, 3]]); assert.deepEqual(s.list('m1', 'trip-cccc'), [[5, 0, 20, 2]]); assert.deepEqual(s.list('m2', ''), []);
  t += 11 * 60e3; assert.deepEqual(s.list('m1', ''), []);
});
test('traffic over the network', async () => {
  const a = await join('9000000008');
  assert.equal((await call('POST', '/api/traffic', { map: 'm1', trip: 'trip-aaaa', pings: [[1, 0, 30, 0]] })).status, 401);
  assert.equal((await call('POST', '/api/traffic', { map: 'm1', trip: 'trip-aaaa', pings: [[1, 0, 30, 0]] }, a)).n, 1);
  assert.deepEqual((await call('GET', '/api/traffic?map=m1')).roads, [[1, 0, 30, 1]]);
  assert.deepEqual((await call('GET', '/api/traffic?map=m1&trip=trip-aaaa')).roads, []);
});
test('delete my account removes everything of mine', async () => {
  const a = await join('9000000009'); await call('PUT', '/api/saved', { data: { x: 1 }, updated: 1 }, a);
  assert.equal((await call('POST', '/api/me/delete', {}, a)).status, 200);
  assert.equal((await call('GET', '/api/me', null, a)).status, 401);
  assert.equal(await db.userByEmail('9000000009@gmail.com'), null); assert.equal(await db.raw.collection('sessions').countDocuments({ userId: { $nin: await db.raw.collection('users').distinct('_id') } }), 0, 'no login left behind');
});
test('traffic tiles: only our region, cached', async () => {
  const get = p => fetch(base + p).then(r => r.status);
  assert.equal(await get('/api/tiles/10/746/460.png'), 200); assert.equal(await get('/api/tiles/10/746/460.png'), 200); assert.equal(tileCalls, 1);
  assert.equal(await get('/api/tiles/10/1/1.png'), 404);
});
test('bad input gets a clear answer, not a crash', async () => {
  assert.equal((await fetch(base + '/api/enter', { method: 'POST', body: '{oops' })).status, 400);
  assert.equal((await fetch(base + '/api/enter', { method: 'POST', body: 'x'.repeat(300e3) }).catch(() => ({ status: 413 }))).status, 413);
  assert.equal((await call('GET', '/nope')).status, 404);
});
test('refuses to start on Render without a database', async () => { await assert.rejects(openDb({}), /MONGODB_URI/); });
test('a phone cannot slip database commands in', async () => {
  await join('9000000010'); const a = await join('9000000011');
  assert.equal((await call('POST', '/api/enter', { email: { $gt: '' }, device: dev(1) })).status, 400); assert.equal((await call('POST', '/api/enter', { email: 'a@b.in', device: { $ne: null } })).status, 400);
  assert.equal((await call('POST', '/api/reports', { kind: ['bump'], lat: 17.87, lon: 82.35 }, a)).status, 400);
  assert.equal((await call('POST', '/api/vote', { id: { $gt: 0 }, still: true }, a)).status, 400);
  const odd = { $set: { x: 1 }, 'a.b': [{ $where: '1' }], name: 'చింతపల్లి' }; await call('PUT', '/api/saved', { data: odd, updated: 5 }, a); assert.deepEqual((await call('GET', '/api/saved', null, a)).data, odd);
});
test('the same email on several phones at once makes one account', async () => {
  const r = await Promise.all([1, 2, 3, 4].map(n => call('POST', '/api/enter', { email: 'same@gmail.com', device: dev(500 + n) }))); assert.deepEqual(r.map(x => x.status), [200, 200, 200, 200]); assert.equal(await db.raw.collection('users').countDocuments({ email: 'same@gmail.com' }), 1);
});

test('admin: the email alone opens nothing, the code does', async () => {
  const enter = (code, n = 700) => call('POST', '/api/enter', { email: 'Admin@example.com', device: dev(n), ...(code !== undefined && { code }) });
  const no = await enter(); assert.equal(no.status, 403); assert.equal(no.admin, true); assert.equal(no.token, undefined); for (const bad of ['', 'secret-78', { $ne: '' }, null]) assert.equal((await enter(bad)).status, 403);
  const a = await enter('secret-77'); assert.equal(a.status, 200); assert.deepEqual(a.user, { email: 'admin@example.com', admin: true }); assert.equal((await call('GET', '/api/me', null, a.token)).user.admin, true);
  const shop = { name: '  Sri  Lakshmi\nTiffins ', kind: 'food', phone: '+91 90000 00000', te: 'శ్రీ లక్ష్మి', lat: 17.8712346, lon: 82.3501, key: 'phone-key-1' }, v0 = (await call('GET', '/api/places')).v;
  const u = await join('guest'); for (const t of [undefined, u]) for (const p of ['', '/edit', '/remove']) assert.equal((await call('POST', '/api/places' + p, { ...shop, id: 1 }, t)).status, t ? 403 : 401); assert.equal((await call('GET', '/api/places')).places.length, 0, 'other people cannot change the map');
  const one = await call('POST', '/api/places', shop, a.token); assert.equal(one.status, 200); assert.equal((await call('POST', '/api/places', shop, a.token)).id, one.id, 'sent twice, stored once');
  let l = await call('GET', '/api/places?v=' + v0); assert.deepEqual(l.places, [{ id: one.id, name: 'Sri Lakshmi Tiffins', kind: 'food', te: 'శ్రీ లక్ష్మి', phone: '+91 90000 00000', lat: 17.871235, lon: 82.3501 }]); assert.deepEqual((({ v, same, places }) => ({ v, same, places }))(await call('GET', '/api/places?v=' + l.v)), { v: l.v, same: true, places: undefined });
  for (const bad of [{ name: 'x' }, { name: { $gt: '' } }, { kind: 'castle' }, { kind: '__proto__' }, { lat: 13 }, { lon: 'x' }, { phone: 'call me' }, { key: 'x' }]) assert.equal((await call('POST', '/api/places', { ...shop, key: 'phone-key-2', ...bad }, a.token)).status, 400, JSON.stringify(bad));
  assert.equal((await call('POST', '/api/places/edit', { ...shop, name: 'New name', id: one.id }, a.token)).status, 200); const m = await call('GET', '/api/places?v=' + l.v); assert.equal(m.places[0].name, 'New name'); assert.equal((await call('POST', '/api/places/edit', { ...shop, id: 9999 }, a.token)).status, 404);
  assert.equal((await call('POST', '/api/places/remove', { id: one.id }, a.token)).status, 200); const e = await call('GET', '/api/places?v=' + m.v); assert.deepEqual(e.places, []); assert.ok(e.v > m.v);
});

test('admin: a new code ends the old admins, no code means no admin, guessing is stopped', async () => {
  const start = async o => { const x = await createApp({ db, ...o }); await new Promise(r => x.listen(0, r)); const go = async (path, body, token) => { const r = await fetch(`http://localhost:${x.address().port}${path}`, { method: body ? 'POST' : 'GET', headers: { ...(token && { Authorization: 'Bearer ' + token }) }, body: body && JSON.stringify(body) }); return { status: r.status, ...(await r.json()) }; }; return { go, end: () => { x.close(); x.closeAllConnections(); } }; }, me = { email: 'boss@example.com', device: dev(710) };
  const a = await start({ adminEmails: 'boss@example.com, second@example.com', adminCode: 'first-code' }), t = (await a.go('/api/enter', { ...me, code: 'first-code' })).token; assert.equal((await a.go('/api/me', null, t)).user.admin, true); a.end();
  const b = await start({ adminEmails: 'boss@example.com', adminCode: 'other-code' }); assert.equal((await b.go('/api/me', null, t)).user.admin, undefined); assert.equal((await b.go('/api/places', { name: 'Shop', kind: 'shop', lat: 17.8, lon: 82.3, key: 'aaaaaaaa' }, t)).status, 403);
  for (let i = 0; i < 10; i++) assert.equal((await b.go('/api/enter', { ...me, code: 'guess' + i })).status, 403); assert.equal((await b.go('/api/enter', { ...me, code: 'other-code' })).status, 429); b.end();
  for (const adminCode of ['', '123', undefined]) { const c = await start({ adminEmails: 'boss@example.com', adminCode }); assert.equal((await c.go('/api/enter', { ...me, code: adminCode || 'x' })).status, 403); c.end(); }
});
