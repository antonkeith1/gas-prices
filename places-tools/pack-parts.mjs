// Packs the online folder into parts of less than 25 MB, to move it to the computer that puts it online. unpack.js there undoes it.
// node pack-parts.mjs <online folder> <parts folder> <made>
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { promisify } from 'node:util';
const brotli = promisify(zlib.brotliCompress);
const [, , src, out, made] = process.argv;
fs.rmSync(out, { recursive: true, force: true }); fs.mkdirSync(out, { recursive: true });
const files = fs.readdirSync(src).sort();
const groups = [[]]; let size = 0;
for (const f of files) { const n = fs.statSync(path.join(src, f)).size; if (size + n > 58e6 && size) { groups.push([]); size = 0; } groups.at(-1).push(f); size += n; }
let next = 0, total = 0;
await Promise.all([1, 2, 3, 4].map(async () => {
  while (next < groups.length) {
    const i = next++;
    const data = Buffer.concat(groups[i].flatMap((f) => { const body = fs.readFileSync(path.join(src, f)), head = Buffer.alloc(6); head.writeUInt16LE(f.length); head.writeUInt32LE(body.length, 2); return [head, Buffer.from(f), body]; }));
    const packed = await brotli(data, { params: { [zlib.constants.BROTLI_PARAM_QUALITY]: 9, [zlib.constants.BROTLI_PARAM_LGWIN]: 24, [zlib.constants.BROTLI_PARAM_SIZE_HINT]: data.length } });
    if (packed.length > 24.5e6) throw new Error('part too big: ' + packed.length);
    fs.writeFileSync(path.join(out, String(i + 1).padStart(3, '0') + '.br'), packed); total += packed.length;
  }
}));
fs.writeFileSync(path.join(out, 'about.json'), JSON.stringify({ made, files: files.length }));
console.log(files.length, 'files in', groups.length, 'parts,', Math.round(total / 1e6), 'MB');
