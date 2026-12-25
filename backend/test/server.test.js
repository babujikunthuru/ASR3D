import test, { before, after } from 'node:test';
import assert from 'node:assert/strict';
import { openDb } from '../src/db.js';
import { createApp, cleanEmail } from '../src/server.js';
import { trafficStore } from '../src/traffic.js';

let app, db, base, tileCalls = 0;
before(async () => {
  db = await openDb({ local: true });
  app = await createApp({ db, tomtomKey: 'k', fetchTile: async () => { tileCalls++; return new Response(new Uint8Array([1, 2, 3])); } });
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
