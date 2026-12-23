// Copies the squares around Boulder into the app. node bundle.mjs <folder of place lists> <App files>/areas
import fs from 'node:fs'; import path from 'node:path';
const [, , lists, out] = process.argv;
const { squares } = JSON.parse(fs.readFileSync(path.join(lists, 'index.json'), 'utf8'));
const names = [399, 400].flatMap((lat) => [-1054, -1053, -1052].map((lon) => lat + '_' + lon));
fs.mkdirSync(out, { recursive: true });
for (const n of names) fs.copyFileSync(path.join(lists, n + '.json'), path.join(out, n + '.json'));
fs.writeFileSync(path.join(out, 'bundled.js'), `// The squares around Boulder that come with the app: [version, places, list]. Made by bundle.mjs
export default {
${names.map((n) => `  '${n}': ['${squares[n][1]}', ${squares[n][0]}, require('./${n}.json')],`).join('\n')}
};
`);
