// The app's search with some squares in it, for the tests. searchWith(<place-search.js>, <squares folder>, ['399_-1053', ...])
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
const opened = new Map();
function open(code) {
  if (!opened.has(code)) {
    const copy = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'ps-')), 'place-search.mjs');
    fs.copyFileSync(code, copy);
    opened.set(code, import(copy));
  }
  return opened.get(code);
}
export async function searchWith(code, dir, squares) {
  const { makeSearch, inOrder, scorePlaces } = await open(code);
  const search = makeSearch();
  for (const s of squares) if (fs.existsSync(path.join(dir, s + '.json'))) await search.add(JSON.parse(fs.readFileSync(path.join(dir, s + '.json'), 'utf8')));
  return { find: search.find, look: (text, spot) => inOrder(search.find(text).found, spot), inOrder, scorePlaces };
}
export const BOULDER = [399, 400].flatMap((lat) => [-1053, -1052, -1054].map((lon) => lat + '_' + lon));
// The square and the ones around it
export const around = (square) => { const [a, b] = square.split('_').map(Number); return [0, -1, 1].flatMap((x) => [0, -1, 1].map((y) => a + x + '_' + (b + y))); };
