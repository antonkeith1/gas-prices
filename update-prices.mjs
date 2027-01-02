// Copies weekly average gas and diesel prices into prices.json, for the Gas Fund app to read.
//   1. EIA, the US government source: 10 cities, 9 states, every region. Diesel: California, every region.
//   2. If EIA doesn't answer: the St. Louis Fed (FRED), which has EIA's prices for 5 regions and the US.
//   3. Beside those, the monthly average of 14 more cities from the Bureau of Labor Statistics (BLS), which needs no key.
//      If BLS doesn't answer, the months already in the file stay.
//   4. From all of these, an estimate for each state without a weekly price (estimates.mjs).
//   5. If only diesel doesn't answer, its weeks already in the file stay.
//   6. If neither EIA nor FRED answers: prices.json stays as it was, and the run fails so GitHub sends an email.
// Keys come from the repository secrets EIA_API_KEY and FRED_API_KEY and are never written anywhere.
import { execFileSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { modelNote, stateEstimates } from './estimates.mjs';

const FILE = 'prices.json';
const WEEKS = 52; // EIA sends at most 5,000 prices at a time, which is 57 weeks of these fuels and areas
const FUELS = { EPMR: 'regular', EPMM: 'midgrade', EPMP: 'premium' };
const DIESEL = 'EPD2D'; // asked for by itself, because of the 5,000
const DIESEL_AREAS = ['SCA', 'R1X', 'R1Y', 'R1Z', 'R10', 'R20', 'R30', 'R40', 'R5XCA', 'R50', 'NUS']; // all that EIA has
const AREAS = [
  'YBOS', 'YORD', 'YCLE', 'YDEN', 'Y44HO', 'Y05LA', 'YMIA', 'Y35NY', 'Y05SF', 'Y48SE', // cities
  'SCA', 'SCO', 'SFL', 'SMA', 'SMN', 'SNY', 'SOH', 'STX', 'SWA', // states
  'R1X', 'R1Y', 'R1Z', 'R10', 'R20', 'R30', 'R40', 'R5XCA', 'R50', 'NUS', // regions and the US
];
const FRED = { R10: 'EC', R20: 'MW', R30: 'GC', R40: 'RM', R50: 'WC', NUS: '' }; // as in GASREGRMW

const CITIES = ['S12B', 'S23B', 'S24A', 'S24B', 'S35A', 'S35C', 'S35D', 'S35E', 'S37A', 'S48A', 'S49C', 'S49E', 'S49F', 'S49G'];
const BLS_FUELS = { 74714: 'regular', 74715: 'midgrade', 74716: 'premium' }; // series APU + city + fuel

const { EIA_API_KEY, FRED_API_KEY } = process.env;
const hide = (text) => [EIA_API_KEY, FRED_API_KEY].filter(Boolean).reduce((t, key) => t.split(key).join('<key>'), String(text));
const isPrice = (price) => price > 0.5 && price < 12;

// curl under its own name: on Dec 22, 2026 EIA's firewall refused Node and made-up app names, and
// accepted curl. The address goes in on stdin, so the key is not in the command
function read(url, query) {
  const text = execFileSync('curl', ['--silent', '--show-error', '--max-time', '60', '--config', '-'], {
    input: `url = "${url}?${new URLSearchParams(query)}"`,
    encoding: 'utf8',
    maxBuffer: 64 * 1024 * 1024,
  });
  if (!text.startsWith('{')) throw new Error('The answer was: ' + text.slice(0, 200));
  return JSON.parse(text);
}

async function tryThreeTimes(name, job) {
  for (let attempt = 1; attempt <= 3; attempt++) {
    try {
      return job();
    } catch (e) {
      console.log(`${name}, try ${attempt} failed. ${hide(e.message)}`);
      if (attempt < 3) await new Promise((done) => setTimeout(done, 20000));
    }
  }
  return null;
}

const emptyAreas = (weeks) => Object.fromEntries(AREAS.map((a) => [a, Object.fromEntries(Object.values(FUELS).map((fuel) => [fuel, weeks.map(() => null)]))]));

const askEia = (products, areas) => {
  const rows = read('https://api.eia.gov/v2/petroleum/pri/gnd/data/', [
    ['api_key', EIA_API_KEY],
    ['frequency', 'weekly'],
    ['data[0]', 'value'],
    ...products.map((p) => ['facets[product][]', p]),
    ...areas.map((a) => ['facets[duoarea][]', a]),
    ['sort[0][column]', 'period'],
    ['sort[0][direction]', 'desc'],
    ['length', String((WEEKS + 2) * areas.length * products.length)],
  ]).response?.data;
  if (!rows?.length) throw new Error('No prices came back.');
  return rows;
};

function fromEia() {
  const rows = askEia(Object.keys(FUELS), AREAS);
  const weeks = [...new Set(rows.map((r) => r.period))].sort().reverse().slice(0, WEEKS);
  const areas = emptyAreas(weeks);
  for (const { period, duoarea, product, value } of rows) {
    const week = weeks.indexOf(period);
    if (week >= 0 && areas[duoarea] && FUELS[product] && isPrice(Number(value))) areas[duoarea][FUELS[product]][week] = Number(value);
  }
  return { via: 'EIA', weeks, areas };
}

// Puts diesel beside the gas of the same weeks. Without an answer the weeks that were in the file stay
function withDiesel(result, rows, before) {
  for (const area of DIESEL_AREAS) {
    result.areas[area].diesel = result.weeks.map((week) => {
      const now = Number(rows?.find((r) => r.duoarea === area && r.period === week)?.value);
      return isPrice(now) ? now : before?.areas[area]?.diesel?.[before.weeks.indexOf(week)] ?? null;
    });
  }
  return result;
}

// Adds the newest weeks for the regions. Cities and states keep the weeks they already have
function fromFred(before) {
  const found = [];
  const diesel = [];
  for (const [area, code] of Object.entries(FRED)) {
    for (const [fuel, name] of [['regular', 'GASREG'], ['midgrade', 'GASMID'], ['premium', 'GASPRM'], ['diesel', 'GASDES']]) {
      const { observations } = read('https://api.stlouisfed.org/fred/series/observations', [
        ['series_id', name + code + 'W'],
        ['api_key', FRED_API_KEY],
        ['file_type', 'json'],
        ['sort_order', 'desc'],
        ['limit', String(WEEKS)],
      ]);
      if (!observations?.length) throw new Error('No prices came back for ' + name + code + 'W.');
      for (const { date, value } of observations) {
        if (fuel === 'diesel') diesel.push({ duoarea: area, period: date, value });
        else if (isPrice(Number(value))) found.push({ area, fuel, week: date, price: Number(value) });
      }
    }
  }
  const weeks = [...new Set([...(before?.weeks || []), ...found.map((f) => f.week)])].sort().reverse().slice(0, WEEKS);
  const areas = emptyAreas(weeks);
  for (const area of AREAS) {
    for (const fuel of Object.values(FUELS)) {
      weeks.forEach((week, i) => { areas[area][fuel][i] = before?.areas[area]?.[fuel]?.[before.weeks.indexOf(week)] ?? null; });
    }
  }
  for (const { area, fuel, week, price } of found) if (weeks.includes(week)) areas[area][fuel][weeks.indexOf(week)] = price;
  return withDiesel({ via: 'FRED', weeks, areas }, diesel, before);
}

// The newest month of each city and fuel: { S35D: { regular: { month: '2026-11', value: 3.41 }, ... } }
function fromBls(before) {
  const metros = structuredClone(before?.metros || {});
  const year = new Date().getFullYear();
  let found = 0;
  for (const [code, fuel] of Object.entries(BLS_FUELS)) {
    const text = execFileSync('curl', ['--silent', '--show-error', '--max-time', '60', '--header', 'Content-Type: application/json', '--data',
      JSON.stringify({ seriesid: CITIES.map((city) => 'APU' + city + code), startyear: String(year - 1), endyear: String(year) }),
      'https://api.bls.gov/publicAPI/v1/timeseries/data/'], { encoding: 'utf8' });
    if (!text.startsWith('{')) throw new Error('The answer was: ' + text.slice(0, 200));
    const { status, message, Results } = JSON.parse(text);
    if (status !== 'REQUEST_SUCCEEDED') throw new Error(String(message));
    for (const { seriesID, data } of Results.series) {
      const city = seriesID.slice(3, 7);
      const [newest] = data
        .filter((r) => /^M(0[1-9]|1[0-2])$/.test(r.period) && isPrice(Number(r.value)))
        .map((r) => ({ month: r.year + '-' + r.period.slice(1), value: Number(r.value) }))
        .sort((a, b) => b.month.localeCompare(a.month));
      if (!newest || !CITIES.includes(city) || metros[city]?.[fuel]?.month > newest.month) continue;
      metros[city] = { ...metros[city], [fuel]: newest };
      found++;
    }
  }
  if (!found) throw new Error('No city prices came back.');
  return metros;
}

const old = (() => { try { return readFileSync(FILE, 'utf8'); } catch { return ''; } })();
const before = old ? JSON.parse(old) : null;

let result = null;
if (EIA_API_KEY) {
  result = await tryThreeTimes('EIA', fromEia);
  if (result) withDiesel(result, await tryThreeTimes('EIA diesel', () => askEia([DIESEL], DIESEL_AREAS)), before);
} else console.log('EIA skipped: there is no EIA_API_KEY secret.');
if (!result && FRED_API_KEY) result = await tryThreeTimes('FRED', () => fromFred(before));
else if (!result) console.log('FRED skipped: there is no FRED_API_KEY secret.');

const problem =
  !result ? 'No source answered.'
  : !(result.areas.NUS.regular[0] > 0) ? 'There is no US price for the newest week.'
  : before && before.weeks[0] > result.weeks[0] ? 'These prices are older than the ones already here.'
  : null;
if (problem) {
  console.log(problem + ' prices.json was not changed.');
  process.exit(1);
}
if (result.via === 'FRED' && before?.weeks[0] === result.weeks[0]) {
  console.log('FRED has nothing newer. prices.json was not changed.');
  process.exit(0);
}
// the weekly prices are saved even when BLS doesn't answer
const fresh = await tryThreeTimes('BLS', () => fromBls(before));
const metros = fresh || before?.metros || {};
// BLS asks for the day its numbers were read. The same numbers as last time keep their day
const sameCities = JSON.stringify(before?.metros) === JSON.stringify(metros);
const blsRead = fresh && !(sameCities && before.blsRead) ? new Date().toISOString().slice(0, 10) : before?.blsRead;

// the prices are saved even when the estimates can't be made: the app then uses the wider area's price
let estimates = {};
try {
  const facts = JSON.parse(readFileSync('state-facts.json', 'utf8'));
  estimates = { model: modelNote(facts), states: stateEstimates(result, metros, facts) };
  // the same estimates as last time keep their date, so a run with nothing new changes nothing
  if (JSON.stringify(before?.states) === JSON.stringify(estimates.states) && before.weeks[0] === result.weeks[0]) estimates.model.made = before.model.made;
  if (Date.now() - new Date(facts.taxes + '-01') > 300 * 864e5) console.log(`The state taxes are from ${facts.taxes}. EIA has newer ones: see MODEL_INTEGRATION.md.`);
} catch (e) {
  console.log('No state estimates this time. ' + e.message);
}
writeFileSync(FILE, JSON.stringify({ source: 'U.S. Energy Information Administration (EIA), weekly retail gasoline and diesel prices, and U.S. Bureau of Labor Statistics (BLS), monthly average prices (metros)', ...result, metros, blsRead, ...estimates }) + '\n');
console.log(`Prices from ${result.via}. Newest week: ${result.weeks[0]}, US diesel then: ${result.areas.NUS.diesel[0]}. Cities from BLS: ${Object.keys(metros).length}, newest month: ${Object.values(metros).map((m) => m.regular?.month || '').sort().pop()}`);
console.log(`States estimated: ${Object.keys(estimates.states || {}).length}`);
