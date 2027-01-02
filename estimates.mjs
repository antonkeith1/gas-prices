// Estimates for the 42 places (41 states and DC) without a weekly gas price of their own. Tested in model/, see MODEL_REPORT.md.
//   A state with a city that has a price: half of the gap between that city and the region.
//   Any other state: half of the gap between its gasoline taxes and the region's.
//   Diesel: all of the gap between its diesel taxes and the region's, in every state but California, which has its own price, and
//   Alaska and Hawaii, which EIA's diesel survey leaves out.
//   Alaska and Hawaii: all of the gap of Anchorage and Honolulu, since the West Coast's fuel does not reach them the same way.
// Each answer is dollars to add to the region's weekly price, so it stays right when that price moves.
export const VERSION = '1.1.0';
const HALF = 0.5;
const MONTHS_KEPT = 6; // an older monthly city price is not used

export const REGIONS = {
  R1X: 'CT ME MA NH RI VT', R1Y: 'DE DC MD NJ NY PA', R1Z: 'FL GA NC SC VA WV',
  R20: 'IL IN IA KS KY MI MN MO NE ND SD OH OK TN WI', R30: 'AL AR LA MS NM TX', R40: 'CO ID MT UT WY', R5XCA: 'AK AZ HI NV OR WA',
};
const CITY_OF = { IL: 'YORD', PA: 'S12B', MI: 'S23B', MO: 'S24B', DC: 'S35A', GA: 'S35C', MD: 'S35E', AZ: 'S48A', HI: 'S49F', AK: 'S49G' };
const ALONE = ['AK', 'HI'];

// 9 of 10 past misses were smaller than this, in dollars, for the average price of an area. From model/test_final_rules.py and
// model/test_city_distance.py. Diesel has none: its real state prices end in 2011, too long ago to promise a range. `month` is for a monthly city price moved by weekly ones
export const RANGES = {
  city: { regular: 0.12, midgrade: 0.14, premium: 0.15 },
  tax: { regular: 0.22, midgrade: 0.25, premium: 0.29 },
  month: { regular: 0.21, midgrade: 0.18, premium: 0.19 },
};

const isPrice = (price) => price > 0.5 && price < 12;
const mean = (list) => list.reduce((sum, x) => sum + x, 0) / list.length;

// How far a city's newest price is from its region's price of the same week or month. null when it can't be told
function cityGap({ weeks, areas }, metros, city, region, fuel) {
  if (areas[city]) {
    const i = weeks.findIndex((_, n) => isPrice(areas[city][fuel]?.[n]) && isPrice(areas[region][fuel]?.[n]));
    return i < 0 ? null : areas[city][fuel][i] - areas[region][fuel][i];
  }
  const { month, value } = metros?.[city]?.[fuel] || {};
  const oldest = new Date(weeks[0] + 'T12:00:00Z');
  oldest.setUTCMonth(oldest.getUTCMonth() - MONTHS_KEPT, 1);
  if (!isPrice(value) || month < oldest.toISOString().slice(0, 7)) return null;
  const then = weeks.map((week, i) => (week.startsWith(month) ? areas[region][fuel]?.[i] : null)).filter(isPrice);
  return then.length ? value - mean(then) : null;
}

function taxGap({ states }, state, members) {
  const gallons = members.reduce((sum, s) => sum + states[s][1], 0);
  return states[state][0] - members.reduce((sum, s) => sum + states[s][0] * states[s][1], 0) / gallons;
}

// { WY: { regular: { add: -0.018, from: 'tax' }, ... }, MI: { regular: { add: 0.062, from: 'S23B' }, ... }, ... }
export function stateEstimates(file, metros, facts) {
  const out = {};
  const note = (state, fuel, add, from) => {
    if (!(Math.abs(add) < (ALONE.includes(state) ? 3 : 1))) throw new Error(`The estimate for ${state} ${fuel} is not right: ${add}`);
    out[state] = { ...out[state], [fuel]: { add: Math.round(add * 1000) / 1000, from } };
  };
  for (const [region, list] of Object.entries(REGIONS)) {
    const members = list.split(' ');
    for (const state of members) {
      const alone = ALONE.includes(state);
      if (!file.areas['S' + state]) { // no weekly gas price of its own
        out[state] = {};
        for (const fuel of Object.keys(RANGES.city)) {
          const gap = CITY_OF[state] ? cityGap(file, metros, CITY_OF[state], region, fuel) : null;
          if (gap !== null) note(state, fuel, gap * (alone ? 1 : HALF), CITY_OF[state]);
          else if (!alone) note(state, fuel, HALF * taxGap(facts, state, members), 'tax'); // else the app shows the region as it is
        }
      }
      if (facts.diesel && !alone) note(state, 'diesel', taxGap(facts.diesel, state, members), 'tax');
    }
  }
  return out;
}

export const modelNote = (facts) => ({ version: VERSION, made: new Date().toISOString().slice(0, 10), taxes: facts.taxes, ranges: RANGES });
