// All storage, in MongoDB. The address comes from MONGODB_URI (MongoDB Atlas or any other MongoDB).
// `--local` starts a throwaway MongoDB on this computer for trying things out.
import { MongoClient } from 'mongodb';

const isDuplicate = e => e?.code === 11000;

export async function openDb({ uri, local, name = 'chinthapalli_maps' } = {}) {
  let engine = null;
  if (!uri) {
    if (!local) throw new Error('MONGODB_URI is not set. Without a database no account could be kept, so the server will not start.');
    const { MongoMemoryServer } = await import('mongodb-memory-server-core');
    engine = await MongoMemoryServer.create({ binary: { version: '8.0.12' } });
    uri = engine.getUri();
  }
  const client = new MongoClient(uri, { maxPoolSize: 10, serverSelectionTimeoutMS: 15000 });
  try { await client.connect(); } catch (e) { await client.close(); await engine?.stop(); throw e; }
  const db = client.db(name), [users, sessions, saved, reports, counters, places] = ['users', 'sessions', 'saved', 'reports', 'counters', 'places'].map(c => db.collection(c));
  await Promise.all([
    users.createIndex({ email: 1 }, { unique: true }),
    sessions.createIndex({ userId: 1, device: 1 }), // a sign-in never ends by itself
    saved.createIndex({ userId: 1, device: 1 }, { unique: true }),
    reports.createIndex({ expires: 1 }, { expireAfterSeconds: 86400 }), // MongoDB removes old reports by itself
    reports.createIndex({ kind: 1, lat: 1, lon: 1 }),
    places.createIndex({ key: 1 }, { unique: true }),
  ]);
  const count = async name => (await counters.findOneAndUpdate({ _id: name }, { $inc: { n: 1 } }, { upsert: true, returnDocument: 'after' })).n, changed = () => count('placesVersion');
  const alive = () => ({ $or: [{ expires: null }, { expires: { $gt: new Date() } }] });

  return {
    ping: () => db.command({ ping: 1 }),
    raw: db,
    async close() { await client.close(); await engine?.stop(); },

    // ---- accounts ----
    async enter(email) { // the account of this email, made now if it is new
      for (let i = 0; ; i++) try { return await users.findOneAndUpdate({ email }, { $setOnInsert: { email, created: new Date() } }, { upsert: true, returnDocument: 'after' }); } catch (e) { if (!isDuplicate(e) || i > 2) throw e; /* two phones at the same moment */ }
    },
    userByEmail: email => users.findOne({ email }),
    async addSession(hash, userId, device, admin = null) { // one sign-in per phone and person
      await sessions.deleteMany({ userId, device });
      await sessions.insertOne({ _id: hash, userId, device, lastSeen: new Date(), ...(admin && { admin }) });
    },
    async userBySession(hash) {
      const s = await sessions.findOneAndUpdate({ _id: hash }, { $set: { lastSeen: new Date() } }), u = s && await users.findOne({ _id: s.userId });
      return u ? { ...u, device: s.device, admin: s.admin || null } : null;
    },
    endSession: hash => sessions.deleteOne({ _id: hash }),
    async removePhone(id, device) {
      await saved.deleteOne({ userId: id, device });
      await sessions.deleteMany({ userId: id, device });
      if (await sessions.findOne({ userId: id })) return;
      await Promise.all([saved.deleteMany({ userId: id }), reports.updateMany({ userId: id }, { $set: { userId: null } }), reports.updateMany({ $or: [{ yes: id }, { no: id }] }, { $pull: { yes: id, no: id } })]);
      await users.deleteOne({ _id: id });
    },

    // ---- saved places: kept as text, so nothing a phone sends can be read as a database command ----
    async getSaved(userId, device) { const s = await saved.findOne({ userId, device }); return s ? { data: JSON.parse(s.data), updated: s.updated } : { data: null, updated: 0 }; },
    async putSaved(userId, device, data, updated) { // the newest change wins
      try { await saved.updateOne({ userId, device, updated: { $lte: updated } }, { $set: { data: JSON.stringify(data), updated } }, { upsert: true }); } catch (e) { if (!isDuplicate(e)) throw e; /* a newer one is already there */ }
    },

    // ---- places added by an admin ----
    // The number goes up after every change, so a phone that has the newest number has the newest list.
    placesVersion: async () => (await counters.findOne({ _id: 'placesVersion' }))?.n ?? 0,
    async listPlaces() { return (await places.find({}, { sort: { _id: 1 }, limit: 20000 }).toArray()).map(p => ({ id: p._id, name: p.name, kind: p.kind, te: p.te, phone: p.phone, lat: p.lat, lon: p.lon })); },
    async addPlace(p, key) {
      const had = await places.findOne({ key }); if (had) return had._id;
      const _id = await count('places');
      try { await places.insertOne({ _id, key, ...p, created: new Date(), updated: new Date() }); } catch (e) { if (!isDuplicate(e)) throw e; return (await places.findOne({ key }))._id; }
      await changed(); return _id;
    },
    async editPlace(id, p) { const r = await places.updateOne({ _id: id }, { $set: { ...p, updated: new Date() } }); if (r.matchedCount) await changed(); return r.matchedCount > 0; },
    async removePlace(id) { const r = await places.deleteOne({ _id: id }); if (r.deletedCount) await changed(); },

    // ---- road reports ----
    async listReports() { // hidden once two more people say "gone" than say "still there"
      const l = await reports.aggregate([{ $match: alive() }, { $addFields: { y: { $size: '$yes' }, n: { $size: '$no' } } }, { $match: { $expr: { $lt: ['$n', { $add: [2, '$y'] }] } } }, { $sort: { _id: -1 } }, { $limit: 5000 }, { $project: { kind: 1, lat: 1, lon: 1, heading: 1, created: 1, y: 1 } }]).toArray();
      return l.map(r => ({ id: r._id, kind: r.kind, lat: r.lat, lon: r.lon, heading: r.heading, t: r.created.getTime(), yes: r.y }));
    },
    async addReport({ kind, lat, lon, heading, userId, ago, minutes }) {
      const created = new Date(Date.now() - ago * 1000), expires = minutes === null ? null : new Date(created.getTime() + minutes * 60e3), near = 0.0004; // about 40 m
      const same = await reports.findOne({ kind, lat: { $gte: lat - near, $lte: lat + near }, lon: { $gte: lon - near, $lte: lon + near }, ...alive() }, { sort: { _id: -1 } });
      if (same) { // reported again: that is a "yes, still there"
        await reports.updateOne({ _id: same._id }, { $addToSet: { yes: userId }, $pull: { no: userId }, ...(expires && { $max: { expires } }) });
        return { id: same._id, merged: true };
      }
      const { n } = await counters.findOneAndUpdate({ _id: 'reports' }, { $inc: { n: 1 } }, { upsert: true, returnDocument: 'after' });
      await reports.insertOne({ _id: n, kind, lat, lon, heading, userId, created, expires, yes: [], no: [] });
      return { id: n };
    },
    async vote(id, userId, still) { const r = await reports.updateOne({ _id: id }, still ? { $addToSet: { yes: userId }, $pull: { no: userId } } : { $addToSet: { no: userId }, $pull: { yes: userId } }); return r.matchedCount > 0; },
  };
}
