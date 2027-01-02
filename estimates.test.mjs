// node --test
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { chmodSync, cpSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { test } from 'node:test';
import { RANGES, REGIONS, stateEstimates } from './estimates.mjs';

const here = import.meta.dirname;
const facts = JSON.parse(readFileSync(path.join(here, 'state-facts.json'), 'utf8'));
const FUELS = ['regular', 'midgrade', 'premium'];
const WEEKLY = ['CA', 'CO', 'FL', 'MA', 'MN', 'NY', 'OH', 'TX', 'WA'];
const weeks = ['2026-12-21', '2026-12-14', '2026-12-07', '2026-11-30', '2026-11-23', '2026-11-16', '2026-11-09', '2026-11-02'];
const flat = (price) => Object.fromEntries(FUELS.map((f) => [f, weeks.map(() => price)]));
const file = (more = {}) => ({ weeks, areas: { ...Object.fromEntries([...Object.keys(REGIONS), 'NUS', ...WEEKLY.map((s) => 'S' + s)].map((a) => [a, flat(3)])), YORD: flat(3.6), ...more } });
const metro = (value, month = '2026-11') => Object.fromEntries(FUELS.map((f) => [f, { month, value }]));

test('every state and DC has a price of its own or an estimate', () => {
  const found = stateEstimates(file(), {}, facts);
  assert.equal(new Set([...Object.keys(found), ...WEEKLY]).size, 51);
  // a state with its own weekly gas price gets only a diesel estimate, and California, which has both, gets none
  for (const s of WEEKLY) assert.deepEqual(Object.keys(found[s] || {}), s === 'CA' ? [] : ['diesel']);
  for (const [state, fuels] of Object.entries(found)) for (const f of FUELS) if (!['AK', 'HI', ...WEEKLY].includes(state)) assert.ok(Number.isFinite(fuels[f].add), state);
});
test('a city counts for half, and all of it in Alaska and Hawaii', () => {
  const found = stateEstimates(file(), { S23B: metro(3.2), S49F: metro(4.5) }, facts);
  assert.deepEqual(found.MI.regular, { add: 0.1, from: 'S23B' });
  assert.deepEqual(found.IL.premium, { add: 0.3, from: 'YORD' });
  assert.deepEqual(found.HI.regular, { add: 1.5, from: 'S49F' });
  assert.equal(found.AK.regular, undefined); // nothing known: the region is shown as it is
});
test('a missing, wrong or old city price falls back to taxes', () => {
  for (const S23B of [undefined, {}, metro(0), metro(null), metro(3.2, '2026-01'), metro(40)]) assert.equal(stateEstimates(file(), { S23B }, facts).MI.regular.from, 'tax');
});
test('taxes: half of the gap to the region, weighted by gallons', () => {
  const states = Object.fromEntries(Object.keys(facts.states).map((s) => [s, [0.3, 100]]));
  states.WY = [0.8, 100];
  const found = stateEstimates(file(), {}, { states });
  assert.equal(found.WY.regular.add, 0.2); // five states: the average is 0.40
  assert.equal(found.UT.regular.add, -0.05);
  assert.equal(found.IA.regular.add, 0);
});
test('diesel: all of the gap, by its own taxes and gallons, and never in Alaska and Hawaii', () => {
  const states = Object.fromEntries(Object.keys(facts.states).map((s) => [s, [0.3, 100]]));
  states.WY = [0.8, 100];
  const found = stateEstimates(file(), { S49F: metro(4.5) }, { states: facts.states, diesel: { states } });
  assert.deepEqual(found.WY.diesel, { add: 0.4, from: 'tax' });
  assert.deepEqual(found.CO.diesel, { add: -0.1, from: 'tax' });
  for (const s of ['AK', 'HI']) assert.ok(found[s] && !('diesel' in found[s]), s);
  // the gas estimates are the same with and without it
  const without = stateEstimates(file(), {}, { states: facts.states });
  for (const s of Object.keys(without)) for (const f of FUELS) assert.deepEqual(stateEstimates(file(), {}, facts)[s][f], without[s][f]);
});
test('diesel of the real tax table: the states that were furthest off move the right way', () => {
  const found = stateEstimates(file(), {}, facts);
  for (const s of ['IL', 'IN', 'WA', 'PA']) assert.ok(found[s].diesel.add > 0.1, s);
  for (const s of ['DE', 'NH', 'OK']) assert.ok(found[s].diesel.add < -0.1, s);
  for (const fuels of Object.values(found)) assert.ok(!fuels.diesel || Math.abs(fuels.diesel.add) < 0.5);
});
test('ranges are there for each kind and fuel', () => {
  for (const r of Object.values(RANGES)) for (const f of FUELS) assert.ok(r[f] > 0.05 && r[f] < 0.5);
});

// The whole job, with a stand-in for curl
function job({ eia = true, diesel = true, bls = true, noFacts, before } = {}) {
  const dir = mkdtempSync(path.join(tmpdir(), 'gas-'));
  for (const f of ['update-prices.mjs', 'estimates.mjs', ...(noFacts ? [] : ['state-facts.json'])]) cpSync(path.join(here, f), path.join(dir, f));
  if (before) writeFileSync(path.join(dir, 'prices.json'), before);
  const products = { EPMR: 3, EPMM: 3.5, EPMP: 3.9 };
  const areas = [...Object.keys(file().areas), 'R10', 'R50'];
  const rows = areas.flatMap((duoarea) => weeks.flatMap((period) => Object.entries(products).map(([product, value]) => ({ period, duoarea, product, value: String(value) }))));
  const diesels = ['NUS', 'R40', 'SCA', 'YDEN'].flatMap((duoarea) => weeks.map((period) => ({ period, duoarea, product: 'EPD2D', value: period === '2026-12-14' ? '99' : '4.5' })));
  const answer = (code) => ({ status: 'REQUEST_SUCCEEDED', message: [], Results: { series: ['S23B', 'S48A'].map((c) => ({ seriesID: 'APU' + c + code, data: [{ year: '2026', period: 'M11', value: '3.4' }] })) } });
  writeFileSync(path.join(dir, 'eia.json'), eia ? JSON.stringify({ response: { data: rows } }) : '<html>Access Denied');
  writeFileSync(path.join(dir, 'diesel.json'), diesel ? JSON.stringify({ response: { data: diesels } }) : '<html>Access Denied');
  for (const c of [74714, 74715, 74716]) writeFileSync(path.join(dir, c + '.json'), bls ? JSON.stringify(answer(c)) : '<html>no');
  writeFileSync(path.join(dir, 'curl'), `#!/bin/sh\ncase "$*" in *7471[456]*) for c in 74714 74715 74716; do case "$*" in *$c*) cat ${dir}/$c.json; esac; done;; *) case "$(cat)" in *EPD2D*) cat ${dir}/diesel.json;; *) cat ${dir}/eia.json;; esac;; esac\n`);
  chmodSync(path.join(dir, 'curl'), 0o755);
  const src = path.join(dir, 'update-prices.mjs');
  writeFileSync(src, readFileSync(src, 'utf8').replace('20000', '1')); // no waiting between tries
  const run = spawnSync('node', [src], { cwd: dir, encoding: 'utf8', env: { ...process.env, PATH: dir + ':' + process.env.PATH, EIA_API_KEY: 'secret-key', FRED_API_KEY: '' } });
  let text = null;
  try { text = readFileSync(path.join(dir, 'prices.json'), 'utf8'); } catch {}
  return { ...run, text, out: text && JSON.parse(text) };
}
test('the job writes prices, cities and estimates, and no key', () => {
  const { status, out, text, stdout } = job();
  assert.equal(status, 0, stdout);
  assert.deepEqual(out.weeks, weeks);
  assert.deepEqual(out.states.MI.regular, { add: 0.2, from: 'S23B' });
  assert.equal(Object.keys(out.states).length, 50);
  assert.match(out.model.version, /^\d+\.\d+\.\d+$/);
  assert.ok(!/NaN|Infinity|secret-key/.test(text + stdout));
  assert.equal(job({ before: text }).text, text); // nothing new: the same file
  const today = new Date().toISOString().slice(0, 10);
  assert.equal(out.blsRead, today);
  // the day stays with numbers that didn't change or couldn't be read again, and moves with new ones
  const then = (metros) => JSON.stringify({ ...out, blsRead: '2026-12-01', metros });
  assert.equal(job({ before: then(out.metros) }).out.blsRead, '2026-12-01');
  assert.equal(job({ before: then(out.metros), bls: false }).out.blsRead, '2026-12-01');
  assert.equal(job({ before: then({}) }).out.blsRead, today);
});
test('no answer from EIA: the file stays as it was and the run fails', () => {
  const before = JSON.stringify({ weeks, areas: file().areas });
  const { status, text } = job({ eia: false, before });
  assert.equal(status, 1);
  assert.equal(text, before);
});
test('no BLS answer: prices and tax estimates are still written', () => {
  const { status, out } = job({ bls: false });
  assert.equal(status, 0);
  assert.equal(out.states.MI.regular.from, 'tax');
});
test('no tax file: prices are still written, without estimates', () => {
  const { status, out } = job({ noFacts: true });
  assert.equal(status, 0);
  assert.equal(out.states, undefined);
  assert.equal(out.areas.NUS.regular[0], 3);
});
test('diesel sits beside gas, only where EIA has it, and wrong prices are left out', () => {
  const { areas, states } = job().out;
  assert.deepEqual(areas.R40.diesel, weeks.map((w) => (w === '2026-12-14' ? null : 4.5)));
  assert.ok(!Object.entries(areas).some(([a, fuels]) => 'diesel' in fuels && /^Y|^S(?!CA)/.test(a)));
  assert.equal(areas.R40.regular[0], 3);
  assert.equal(states.MI.diesel.from, 'tax');
});
test('no diesel answer: gas is still new, and diesel keeps the weeks it had', () => {
  const before = job().out;
  before.weeks = ['2026-12-14', '2026-12-07'];
  for (const a of Object.values(before.areas)) for (const f of Object.keys(a)) a[f] = [4.4, 4.3];
  const { status, out } = job({ diesel: false, before: JSON.stringify(before) });
  assert.equal(status, 0);
  assert.equal(out.areas.NUS.regular[0], 3);
  assert.deepEqual(out.areas.NUS.diesel.slice(0, 4), [null, 4.4, 4.3, null]);
  assert.equal(job({ diesel: false }).status, 0);
});
