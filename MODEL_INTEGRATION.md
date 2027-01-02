# How the estimates get into the app

1. `.github/workflows/update-prices.yml` runs `node update-prices.mjs` Monday to Wednesday evening, as before.
2. It reads EIA (2 requests, the second for diesel) and BLS (3 requests), checks them, and calls `estimates.mjs`, which needs no internet and no add-ons.
3. Everything goes into `prices.json`. jsDelivr and GitHub deliver it, and the phone keeps the last copy for when it is offline.
4. The app (`src/logic/gas-prices.js`, `estimateHere`) picks the most local price and shows it in `src/screens/gas-near-me.js`.

## What is new in prices.json

`source`, `via`, `weeks`, `areas` and `metros` are as they were. Versions of the app that don't know the two new parts ignore them.
`blsRead` is the day the numbers in `metros` were read, which BLS asks to be shown.

```
"model":  { "version": "1.1.0", "made": "2026-12-28", "taxes": "2026-07", "ranges": { "city": { "regular": 0.12, ... }, "tax": ..., "month": ... } }
"states": { "MI": { "regular": { "add": 0.114, "from": "S23B" }, "midgrade": ..., "premium": ... }, "WY": { "regular": { "add": -0.043, "from": "tax" }, ... } }
```

`diesel` is there for every state but California (own price), Alaska and Hawaii (not in EIA's survey), always `from` `tax`. The eight other states with a
weekly gas price are in `states` only for it.

`add` is dollars to add to the region's newest weekly price. `from` is the city it goes by, or `tax`. One file instead of a separate `predictions.json`,
because it adds about 9 KB with the cities, always matches its prices, and is one download less. A sum to add can't go out of date the way a price can.

## When something is missing

| Missing | What happens |
|---|---|
| EIA and FRED | The file stays as it was, the run fails, GitHub sends an email |
| BLS | The last month of each city stays. After 6 months the tax rule takes over |
| `state-facts.json`, or an estimate that makes no sense | Prices are saved without estimates |
| `states` in the app's file | The app shows the region's price, as before |
| Diesel, when EIA doesn't send it | Gas is still saved. Diesel keeps the weeks it had |
| One area's newest week | Its last price, moved by the wider area |
| Internet on the phone | The last file, with its date. Trips and fill-ups never wait for prices |

BLS answers a limited number of requests a day for each internet address when no key is used, and GitHub's computers share addresses. In testing here one
address ran out after a few requests. The job tries 3 times and three evenings a week, and cities only change monthly. If `metros` stays empty, a free BLS key is the fix.

## Tests

- `node --test`: the rules, and the whole job with stand-ins for EIA and BLS.
- `model/`: `pip install -r model/requirements.txt`, then in `model/` run `python test_known_places.py`, `test_unseen_places.py`, `test_state_rules.py`,
  `test_monthly_cities.py`, `test_diesel_states.py`, `test_city_distance.py`, `test_final_rules.py`, `test_forecasts.py` and then `check_forecast.py`. Each takes under a minute.

## Keeping it current

- Taxes, in February and August: `sh model/download.sh <folder>`, add `pr_all.csv` and `pr_ex_mg.xlsx` from EIA, then in `model/` run
  `python prepare_data.py <folder>` and `python state_facts.py`. The job's log says so when the taxes are over 10 months old.
  It needs `pdftotext` for the old tax tables. Read New York's note in the new tax table, and change `NOT_IN_DIESEL_TAX` if it did.
- Once a year: run the tests again. If a rule no longer beats the region, take it out. If the ranges changed, update `RANGES` in `estimates.mjs`.
- Raise `VERSION` in `estimates.mjs` with every change to a rule or range.
- If EIA adds or drops a state, change `AREAS` in `update-prices.mjs`. The estimates follow by themselves.

## Cost

Nothing new to pay. The job uses 5 requests a run and a few seconds. `prices.json` grows from 29 to about 37 KB. The phone does one addition.

## Not changed

The 10% cushion, trip costs, fill-ups, the user's own pump price and how it moves, station savings, and what stays on the phone.
No personal data is used or sent.
