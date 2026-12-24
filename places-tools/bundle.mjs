// Copies the squares around Boulder and the index into the app. node bundle.mjs <squares folder> <online folder> "<App files>/src/place-lists"
import fs from 'node:fs';
import path from 'node:path';
const [, , squares, online, out] = process.argv;
const names = [399, 400].flatMap((lat) => [-1054, -1053, -1052].map((lon) => lat + '_' + lon));
fs.mkdirSync(path.join(out, 'boulder'), { recursive: true });
for (const n of names) fs.copyFileSync(path.join(squares, n + '.json'), path.join(out, 'boulder', n + '.json'));
const { made, blocks } = JSON.parse(fs.readFileSync(path.join(online, 'index.json'), 'utf8'));
fs.writeFileSync(path.join(out, 'us-index.json'), JSON.stringify({ made, blocks }));
fs.writeFileSync(path.join(out, 'bundled.js'), `// The lists that come with the app. Made by places-tools/bundle.mjs
export const INDEX = require('./us-index.json'); // which files the lists for the whole country are in. See areas.js
// The squares around Boulder. Each is only opened when it is needed, so the app opens faster
export const BOULDER = {
${names.map((n) => `  '${n}': () => require('./boulder/${n}.json'),`).join('\n')}
};
`);
