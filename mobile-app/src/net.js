// Talks to the backend. Everything here may fail at any time: the map and guidance never depend on it.
import { phone } from './native.js';
const store = { get: (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } }, set: (k, v) => { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, JSON.stringify(v)); } catch { /* storage full */ } } };
export { store };
const old = store.get('user', null); if (old && !old.email) { const m = String(old.login || '').includes('@') ? { email: old.login } : null; store.set('user', m); store.set('token', null); } // accounts of the first version had a password
export const net = {
  server: (typeof __SERVER__ === 'string' && __SERVER__) || store.get('server', ''), token: store.get('token', null), user: store.get('user', null), ok: null, tomtom: false, needCode: null, code: null, onChange() {}, onUser() {}, onCode() {},
  setServer(u) { u = u.trim().replace(/\/+$/, ''); if (u && !/^https?:\/\//.test(u)) u = 'https://' + u; if (u.startsWith('http://') && !/^http:\/\/localhost[:/]?/.test(u + '/')) throw new Error('The address must start with https://'); this.server = u; store.set('server', u || null); this.ok = null; },
  async call(method, path, body, wait = 15000, again = false) {
    if (!this.server) throw Object.assign(new Error('The server is not connected yet.'), { offline: true });
    let r, j; const token = this.token;
    try { r = await fetch(this.server + path, { method, headers: { ...(body && { 'Content-Type': 'application/json' }), ...(token && { Authorization: 'Bearer ' + token }) }, body: body && JSON.stringify(body), signal: AbortSignal.timeout(wait) }); j = await r.json(); }
    catch { this.set(false); throw Object.assign(new Error(navigator.onLine ? 'The server did not answer. It may be starting up: try again in a minute.' : 'No network. The map and directions still work.'), { offline: true }); }
    this.set(true); if (r.status === 401 && token && path !== '/api/enter') { if (token === this.token) { this.token = null; store.set('token', null); } if (!again && await this.join()) return this.call(method, path, body, wait, true); } // the person never has to sign in again
    if (r.status === 403 && j.admin && path !== '/api/enter') { this.token = null; store.set('token', null); this.ask4code(j.error); }
    if (!r.ok) throw Object.assign(new Error(j.error || 'The server answered ' + r.status), { status: r.status, admin: !!j.admin }); return j;
  },
  set(ok) { if (ok !== this.ok) { this.ok = ok; this.onChange(ok); } },
  // An admin's phone gives the secret code once. The code itself is not kept.
  ask4code(why) { this.needCode = why; this.onCode(why); },
  // The person is signed in on the phone at once, also without network. The server is told as soon as it can be reached.
  signIn(email) { this.token = this.needCode = this.code = null; this.fresh = true; this.user = email ? { email } : null; store.set('token', null); store.set('user', this.user); this.onUser(); },
  join() {
    const u = this.user; if (!u?.email || !this.server) return Promise.resolve(false); if (this.token) return Promise.resolve(true); if (this.needCode && !this.code) return Promise.resolve(false);
    return this.joining ||= (async () => { try { const s = await this.call('POST', '/api/enter', { email: u.email, device: await phone.device(), ...(this.code && { code: this.code }) }, 75e3); if (this.user !== u) return false; this.token = s.token; store.set('token', s.token); this.needCode = this.code = null; u.admin = !!s.user.admin; store.set('user', u); this.onUser(); return true; } catch (e) { this.why = e.message; if (e.admin && this.user === u) { this.code = null; this.ask4code(e.message); } return false; } finally { this.joining = null; } })();
  },
  // reports and votes made without network wait here
  queue: store.get('queue', []),
  later(path, body) { this.queue.push({ path, body, t: Date.now() }); this.queue = this.queue.slice(-200); store.set('queue', this.queue); return this.flush(); },
  async flush() {
    if (this.flushing || !this.queue.length || !this.token && !await this.join()) return; this.flushing = true;
    try { for (;;) { const i = this.queue.findIndex(q => q.path !== '/api/places' || this.user?.admin), q = this.queue[i]; if (!q) break; try { await this.call('POST', q.path, { ...q.body, ago: Math.round((Date.now() - q.t) / 1000) }); } catch (e) { if (e.offline || e.admin || e.status === 401 || e.status === 429 || e.status >= 500) break; } this.queue = this.queue.filter(x => x !== q); store.set('queue', this.queue); } } finally { this.flushing = false; }
  },
};
