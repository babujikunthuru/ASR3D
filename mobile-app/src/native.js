// Phone features. In a plain browser (used for testing) the browser's own location and voice are used instead.
import { Capacitor, registerPlugin } from '@capacitor/core';
export const isApp = Capacitor.isNativePlatform(); const Nav = isApp ? registerPlugin('Nav') : null; let asked = false;
export const phone = {
  async watch(onFix, onState) {
    if (isApp) { if (!asked) { asked = true; Nav.addListener('location', onFix); Nav.addListener('gps', s => onState({ on: s.on })); Nav.addListener('resume', () => Nav.watch().then(onState)); } const s = await Nav.watch(); onState(s); return s; }
    return new Promise(res => { if (asked) return res(); asked = true; navigator.geolocation.watchPosition(p => { const c = p.coords; onFix({ lat: c.latitude, lon: c.longitude, acc: c.accuracy, ...(c.speed != null && { speed: c.speed }), ...(c.heading != null && !Number.isNaN(c.heading) && { heading: c.heading }), time: p.timestamp }); res(); }, e => { onState({ allowed: e.code !== 1 }); res(); }, { enableHighAccuracy: true, maximumAge: 0 }); });
  },
  start: (title, text) => Nav?.startGuidance({ title, text }).catch(() => {}), update: (title, text) => Nav?.updateGuidance({ title, text }), stop: () => Nav?.stopGuidance(),
  bars: dark => Nav?.bars({ dark }), awake: on => Nav?.keepAwake({ on }), settings: app => Nav?.openSettings({ app }), hush: () => isApp ? Nav.hush() : window.speechSynthesis?.cancel(),
  speak(text, lang, flush) { if (isApp) return Nav.speak({ text, lang: lang === 'te' ? 'te-IN' : 'en-IN', flush }); (window.__spoken ||= []).push(text); },
  // the phone's own list of Google accounts; null when nothing was chosen
  pickAccount: async () => isApp ? (await Nav.pickAccount()).email || null : null,
  // a secret number of this phone that stays the same when the app is installed again
  device: async () => { if (isApp) return (await Nav.device()).id; let d = localStorage.getItem('device'); if (!d) { d = [...crypto.getRandomValues(new Uint8Array(32))].map(b => b.toString(16).padStart(2, '0')).join(''); localStorage.setItem('device', d); } return d; },
  hasVoice: async lang => isApp ? (await Nav.hasVoice({ lang: lang === 'te' ? 'te-IN' : 'en-IN' })).ok : true,
};
