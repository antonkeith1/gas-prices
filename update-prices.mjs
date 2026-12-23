// Copies EIA's weekly average gas prices into prices.json, for the Gas Fund app to read.
// The EIA key comes from the repository secret EIA_API_KEY and is never written anywhere.
import { execFileSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';

const FILE = 'prices.json';
const WEEKS = 60;
const FUELS = { EPMR: 'regular', EPMP: 'premium' };
const AREAS = [
  'YBOS', 'YORD', 'YCLE', 'YDEN', 'Y44HO', 'Y05LA', 'YMIA', 'Y35NY', 'Y05SF', 'Y48SE', // cities
  'SCA', 'SCO', 'SFL', 'SMA', 'SMN', 'SNY', 'SOH', 'STX', 'SWA', // states
  'R1X', 'R1Y', 'R1Z', 'R10', 'R20', 'R30', 'R40', 'R5XCA', 'R50', 'NUS', // regions and the US
];

const key = process.env.EIA_API_KEY;
if (!key) throw new Error('Add the EIA_API_KEY secret first: Settings, Secrets and variables, Actions.');

const query = new URLSearchParams([
  ['api_key', key],
  ['frequency', 'weekly'],
  ['data[0]', 'value'],
  ...Object.keys(FUELS).map((f) => ['facets[product][]', f]),
  ...AREAS.map((a) => ['facets[duoarea][]', a]),
  ['sort[0][column]', 'period'],
  ['sort[0][direction]', 'desc'],
  ['length', String((WEEKS + 2) * AREAS.length * 2)],
]);

// Read with curl, under curl's own name: on Dec 22, 2026 EIA's firewall refused Node and made-up
// app names, and accepted curl. The address goes in on stdin, so the key is not in the command
function read() {
  const url = 'https://api.eia.gov/v2/petroleum/pri/gnd/data/?' + query;
  const text = execFileSync('curl', ['--silent', '--show-error', '--max-time', '60', '--config', '-'], {
    input: `url = "${url}"`,
    encoding: 'utf8',
    maxBuffer: 64 * 1024 * 1024,
  });
  if (!text.startsWith('{')) throw new Error('EIA answered: ' + text.split(key).join('<key>').slice(0, 300));
  const data = JSON.parse(text).response?.data;
  if (!data?.length) throw new Error('EIA sent no prices: ' + text.split(key).join('<key>').slice(0, 300));
  return data;
}

let rows;
for (let attempt = 1; !rows; attempt++) {
  try {
    rows = read();
  } catch (e) {
    console.log('Try ' + attempt + ' failed. ' + String(e.message).split(key).join('<key>'));
    if (attempt === 3) process.exit(1); // prices.json stays as it was
    await new Promise((done) => setTimeout(done, 20000));
  }
}

const weeks = [...new Set(rows.map((r) => r.period))].sort().reverse().slice(0, WEEKS);
const areas = Object.fromEntries(AREAS.map((a) => [a, { regular: weeks.map(() => null), premium: weeks.map(() => null) }]));
for (const { period, duoarea, product, value } of rows) {
  const week = weeks.indexOf(period);
  const price = Number(value);
  if (week >= 0 && areas[duoarea] && FUELS[product] && price > 0.5 && price < 12) areas[duoarea][FUELS[product]][week] = price;
}
if (!/^\d{4}-\d\d-\d\d$/.test(weeks[0]) || !(areas.NUS.regular[0] > 0)) throw new Error('EIA sent no US price for the newest week.');

const before = (() => { try { return readFileSync(FILE, 'utf8'); } catch { return ''; } })();
const after = JSON.stringify({ source: 'U.S. Energy Information Administration (EIA), weekly retail gasoline prices', weeks, areas }) + '\n';
if (before && JSON.parse(before).weeks[0] > weeks[0]) throw new Error('EIA sent older prices than the ones already here.');
writeFileSync(FILE, after);
console.log((after === before ? 'No change. ' : 'Updated. ') + 'Newest week: ' + weeks[0]);
