// Unpacks the parts folder into the unpacked folder, for Cloudflare. pack-parts.mjs made the parts
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');

const parts = path.join(__dirname, 'parts');
const out = path.join(__dirname, 'unpacked');
const { made, files } = JSON.parse(fs.readFileSync(path.join(parts, 'about.json'), 'utf8'));
const done = path.join(__dirname, 'unpacked.txt');
if (fs.existsSync(done) && fs.readFileSync(done, 'utf8') === made && fs.readdirSync(out).length === files) {
  console.log('The lists are already unpacked.');
  process.exit();
}
fs.rmSync(out, { recursive: true, force: true });
fs.mkdirSync(out);
let count = 0;
for (const name of fs.readdirSync(parts).filter((f) => f.endsWith('.br')).sort()) {
  const data = zlib.brotliDecompressSync(fs.readFileSync(path.join(parts, name)), { maxOutputLength: 2 ** 31 - 1 });
  for (let at = 0; at < data.length; ) {
    const [length, size] = [data.readUInt16LE(at), data.readUInt32LE(at + 2)];
    const file = data.toString('utf8', at + 6, at + 6 + length);
    if (!/^[\w.-]+$/.test(file)) throw new Error('Unexpected file name in ' + name);
    at += 6 + length;
    fs.writeFileSync(path.join(out, file), data.subarray(at, at + size));
    at += size;
    count++;
  }
  console.log(`Unpacked ${count} of ${files} files`);
}
if (count !== files) throw new Error('Some lists are missing.');
fs.writeFileSync(done, made);
