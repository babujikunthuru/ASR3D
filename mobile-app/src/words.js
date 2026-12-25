// Spoken and written guidance in English and Telugu.
export function far(m, lang = 'en') { // for the ear
  const te = lang === 'te';
  if (m >= 950) { const k = m < 9500 ? Math.round(m / 100) / 10 : Math.round(m / 1000); return te ? `${k} కిలోమీటర్ల` : k === 1 ? '1 kilometre' : `${k} kilometres`; }
  const r = m >= 200 ? Math.round(m / 50) * 50 : Math.max(10, Math.round(m / 10) * 10); return te ? `${r} మీటర్ల` : `${r} metres`;
}
export const short = m => m >= 9950 ? `${Math.round(m / 1000)} km` : m >= 950 ? `${(m / 1000).toFixed(1)} km` : m >= 200 ? `${Math.round(m / 50) * 50} m` : `${Math.round(m / 10) * 10} m`; // for the eye
export const minutes = s => { const m = Math.max(1, Math.round(s / 60)); return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')} min`; };
const ORD = ['', 'first', 'second', 'third', 'fourth', 'fifth', 'sixth'];
const ORD_TE = ['', 'మొదటి', 'రెండవ', 'మూడవ', 'నాలుగవ', 'ఐదవ', 'ఆరవ'];

const EN = { turn_left: 'turn left', turn_right: 'turn right', slight_left: 'bear left', slight_right: 'bear right', sharp_left: 'take a sharp left', sharp_right: 'take a sharp right', keep_left: 'keep left', keep_right: 'keep right', uturn: 'make a U-turn' };
const TE = { turn_left: 'ఎడమవైపు తిరగండి', turn_right: 'కుడివైపు తిరగండి', slight_left: 'కొంచెం ఎడమవైపు వెళ్ళండి', slight_right: 'కొంచెం కుడివైపు వెళ్ళండి', sharp_left: 'పూర్తిగా ఎడమవైపు తిరగండి', sharp_right: 'పూర్తిగా కుడివైపు తిరగండి', keep_left: 'ఎడమవైపు ఉండండి', keep_right: 'కుడివైపు ఉండండి', uturn: 'యూ టర్న్ తీసుకోండి' };
const WARN = { 1: 'Speed bump ahead', 3: 'Railway crossing ahead', 6: 'Water crossing ahead', 7: 'Sharp bend ahead', 5: 'Bridge ahead', 2: 'Traffic signal ahead', 4: 'Toll gate ahead', r_bump: 'Speed bump ahead', r_jam: 'Vehicles stopped ahead', r_accident: 'Accident reported ahead', r_closed: 'Road reported closed ahead', r_water: 'Water on the road ahead', r_animals: 'Animals on the road ahead', r_roadwork: 'Road work ahead', r_damage: 'Damaged road ahead' };
const WARN_TE = { 1: 'ముందు స్పీడ్ బ్రేకర్ ఉంది', 3: 'ముందు రైల్వే గేటు ఉంది', 6: 'ముందు రోడ్డుపై వాగు ఉంది', 7: 'ముందు ప్రమాదకరమైన మలుపు ఉంది', 5: 'ముందు వంతెన ఉంది', 2: 'ముందు ట్రాఫిక్ సిగ్నల్ ఉంది', 4: 'ముందు టోల్ గేటు ఉంది', r_bump: 'ముందు స్పీడ్ బ్రేకర్ ఉంది', r_jam: 'ముందు వాహనాలు ఆగి ఉన్నాయి', r_accident: 'ముందు ప్రమాదం జరిగింది', r_closed: 'ముందు రోడ్డు మూసి ఉంది', r_water: 'ముందు రోడ్డుపై నీళ్ళు ఉన్నాయి', r_animals: 'ముందు రోడ్డుపై పశువులు ఉన్నాయి', r_roadwork: 'ముందు రోడ్డు పనులు జరుగుతున్నాయి', r_damage: 'ముందు రోడ్డు పాడైంది' };

export const turnText = t => t.type === 'arrive' ? (t.name || 'Your destination') : t.type === 'round' ? `Roundabout, ${ORD[t.exit] || t.exit + 'th'} exit` : EN[t.type][0].toUpperCase() + EN[t.type].slice(1);
export const warnText = e => e.kind === 5 && e.name ? `${e.name} bridge` : (WARN[e.kind] || '').replace(' ahead', '').replace(' reported', '');
const cap = s => s[0].toUpperCase() + s.slice(1);

export function say(lang, what, o) {
  const te = lang === 'te';
  if (what === 'start') return te ? `${far(o.d, 'te')} ప్రయాణం మొదలైంది.` : `Starting. ${cap(far(o.d))} to ${o.name || 'your destination'}.`;
  if (what === 'straight') return te ? `${far(o.d, 'te')}ు నేరుగా వెళ్ళండి.` : `Go straight for ${far(o.d)}.`;
  if (what === 'reroute') return te ? 'దారి మారింది. కొత్త దారి చూపిస్తున్నాను.' : 'New route.';
  if (what === 'enter') return te ? `${o.te || o.name} గ్రామంలోకి ప్రవేశిస్తున్నారు.`.replace('చింతపల్లి గ్రామంలోకి', 'చింతపల్లిలోకి') : `Entering ${o.name}.`;
  if (what === 'warn') return (te ? WARN_TE : WARN)[o.kind] + '.';
  if (what === 'arrive') { const s = o.side; return te ? `మీ గమ్యం చేరుకున్నారు.${s ? (s < 0 ? ' అది ఎడమవైపు ఉంది.' : ' అది కుడివైపు ఉంది.') : ''}` : `You have arrived${o.name ? ' at ' + o.name : ''}.${s ? ` It is on your ${s < 0 ? 'left' : 'right'}.` : ''}`; }
  // turns
  if (o.type === 'arrive') return te ? `${far(o.d, 'te')} దూరంలో మీ గమ్యం ఉంది.` : `Your destination is in ${far(o.d)}.`;
  const act = o.type === 'round' ? (te ? `రౌండ్‌అబౌట్ వద్ద ${ORD_TE[o.exit] || o.exit} దారిలో వెళ్ళండి` : `at the roundabout take the ${ORD[o.exit] || o.exit + 'th'} exit`) : (te ? TE : EN)[o.type];
  const road = !te && o.name && o.d ? ` onto ${o.name}` : '', then = o.then && o.then.type !== 'arrive' && o.then.type !== 'round' ? (te ? `. తర్వాత ${TE[o.then.type]}` : `, then ${EN[o.then.type]}`) : '';
  return (o.d ? (te ? `${far(o.d, 'te')} తర్వాత ${act}` : `In ${far(o.d)}, ${act}${road}`) : cap(act) + then) + '.';
}
