// Which roads the 3D view draws, and how wide. Shared by the 3D builder and by data-build/roads.mjs, which keeps houses off these roads.
const CLASS = { motorway: 5, trunk: 5, primary: 4, secondary: 3, tertiary: 3 }, WIDE = { motorway: 9, trunk: 8.5, primary: 8, secondary: 7, tertiary: 6, service: 3.4, track: 2.8 };
export function road(p) { // map properties -> { c class, w metres, k look } or null
  if (p.is_tunnel || /ferry|aeroway|pier/.test(p.kind)) return null; const kd = (p.kind_detail || '').replace('_link', ''), rail = p.kind === 'rail'; if (rail && /subway|proposed|abandoned/.test(kd) || /steps|sidewalk|crossing|corridor/.test(kd)) return null;
  const c = rail ? -1 : CLASS[kd] ?? (p.kind === 'path' || p.kind === 'other' || kd === 'track' ? 0 : 1); return { c, w: rail ? 3.4 : WIDE[kd] ?? (c === 0 ? 2 : 4.6), k: rail ? 'rail' : c >= 3 ? 'main' : c === 1 ? 'small' : 'dirt' };
}
