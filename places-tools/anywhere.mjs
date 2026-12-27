// Tests the search all over the US with random schools from schools-us.py: is each found by its name, and by its street address?
// node anywhere.mjs <place-search.js> <squares folder> <schools file> [part, parts]
import fs from 'node:fs';
import { around, searchWith } from './lists.mjs';
const [, , code, dir, file, part = 0, parts = 1] = process.argv;
const miles = (a, b) => Math.hypot(a.lat - b.latitude, (a.lon - b.longitude) * Math.cos((a.lat * Math.PI) / 180)) * 69.1;
const all = JSON.parse(fs.readFileSync(file)).filter((o) => o.status !== 'Inactive' && o.lat && !['PR', 'GU', 'VI', 'AS', 'MP', 'BI', 'AE', 'AP'].includes(o.state.trim()));
for (const o of all.filter((_, i) => i % parts === +part)) {
  const s = await searchWith(code, dir, around(Math.floor(o.lat * 10) + '_' + Math.floor(o.lon * 10)));
  const spot = { latitude: o.lat + 0.03, longitude: o.lon + 0.03 }; // the person is about 3 miles away
  const name = o.name.replace(/\bEL(EM)?\b/i, 'Elementary').replace(/\bH S\b/i, 'High School').replace(/\bSCH\b/i, 'School');
  const byName = s.look(name, spot).slice(0, 8).findIndex((p) => miles(o, p.spot) < 0.5);
  const street = (o.street || '').trim(); const plain = /^\d+[A-Za-z]? .*[A-Za-z]/.test(street) && !/^\d+ *(p\.? ?o|box)/i.test(street);
  const found = plain ? s.look(street, spot).filter((p) => p.kind === 'address') : [];
  console.log(JSON.stringify({ state: o.state.trim(), name, street, city: o.city, byName, plain, address: !found.length ? null : +miles(o, found[0].spot).toFixed(2), best: !found.length ? null : +Math.min(...found.map((p) => miles(o, p.spot))).toFixed(2), n: found.length }));
}
