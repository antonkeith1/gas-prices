// Tests the search around Boulder. node score.mjs <place-search.js> <folder of place lists> [list of searches]
import fs from 'node:fs'; import path from 'node:path';
const [, , code, dir, asked = 'queries.txt'] = process.argv, here = import.meta.dirname;
fs.copyFileSync(code, '/tmp/place-search.mjs');
const { makeSearch, inOrder } = await import('/tmp/place-search.mjs?' + Date.now());
const lists = [399, 400].flatMap((lat) => [-1054, -1053, -1052].map((lon) => JSON.parse(fs.readFileSync(path.join(dir, `${lat}_${lon}.json`), 'utf8'))));
let t = performance.now(); const search = await makeSearch(lists); console.log('ready in', Math.round(performance.now() - t), 'ms,', search.count, 'places');
const HOME = { latitude: 39.985, longitude: -105.25 }; // Table Mesa and Broadway
const look = (text, spot = HOME) => inOrder(search.find(text).found, spot);
const say = (p) => (p.name || p.street) + (p.name && p.street ? ' (' + p.street + ')' : '');
const lines = fs.readFileSync(path.join(here, asked), 'utf8').split('\n').filter((l) => l.includes('=>'));
const n = { 1: 0, 3: 0, 8: 0 }; const times = [];
for (const l of lines) {
  const [q, want] = l.split(' => '); t = performance.now(); const got = look(q); times.push(performance.now() - t);
  const at = got.findIndex((p) => new RegExp(want, 'i').test(p.name) || new RegExp(want, 'i').test(p.street) || new RegExp(want, 'i').test(p.name + ' ' + p.street));
  for (const k of [1, 3, 8]) if (at >= 0 && at < k) n[k]++;
  if (at !== 0) console.log((at < 0 || at > 7 ? 'MISS ' : 'low  ') + q + '  [' + (at + 1) + ']  ' + got.slice(0, 4).map(say).join(' ; '));
}
console.log(`written list: ${lines.length}. first ${n[1]}, top 3 ${n[3]}, top 8 ${n[8]}. slowest ${Math.round(Math.max(...times))} ms, usual ${times.sort((a, b) => a - b)[times.length >> 1].toFixed(1)} ms`);
if (asked !== 'queries.txt') process.exit();
// machine-made slips over every main South Boulder place
let seed = 7; const rnd = (k) => (seed = (seed * 48271) % 2147483647) % k;
const slip = (s) => { const i = 1 + rnd(s.length - 1), c = 'abcdefghijklmnopqrstuvwxyz'[rnd(26)]; return [s.slice(0, i) + s.slice(i + 1), s.slice(0, i) + c + s.slice(i), s.slice(0, i) + c + s.slice(i + 1), s.slice(0, i - 1) + s[i] + s[i - 1] + s.slice(i + 1)][rnd(4)]; };
const south = lists[1].places.filter((p, i) => i % 3 === 0 && p[4] && p[1] > 4000 && p[2] < 9500);
const ways = {
  'exact name': (x) => x, 'one slip': slip, 'two slips': (x) => slip(slip(x)), 'no spaces': (x) => x.replace(/ /g, ''),
  'first 6 letters': (x) => x.slice(0, 6), 'first two words': (x) => x.split(' ').slice(0, 2).join(' '), 'words swapped': (x) => x.split(' ').reverse().join(' '),
};
for (const [way, change] of Object.entries(ways)) {
  const c = { 1: 0, 3: 0, 8: 0 }; let total = 0; const missed = [];
  for (const p of south) {
    const q = change(p[0].toLowerCase()); if (q.length < 3) continue; total++;
    const at = look(q).findIndex((g) => g.name === p[0] || Math.hypot(g.spot.latitude - 39.9 - p[1] / 1e5, g.spot.longitude + 105.3 - p[2] / 1e5) < 0.0012 && g.name.slice(0, 4) === p[0].slice(0, 4));
    for (const k of [1, 3, 8]) if (at >= 0 && at < k) c[k]++;
    if (at < 0 || at > 7) missed.push(q);
  }
  console.log(`${way}: ${total} South Boulder places. first ${(100 * c[1] / total).toFixed(1)}%, top 3 ${(100 * c[3] / total).toFixed(1)}%, top 8 ${(100 * c[8] / total).toFixed(1)}%  e.g. ${missed.slice(0, 8).join(' ; ')}`);
}
