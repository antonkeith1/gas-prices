# gas-prices

Weekly average prices of regular, mid-grade and premium gas and diesel for US cities, states and regions, copied to `prices.json` by a
scheduled job (Monday, Tuesday and Wednesday evenings).

| Order | Source | Covers | Key (repository secret) |
|---|---|---|---|
| 1 | U.S. Energy Information Administration (EIA) | 10 cities, 9 states, all regions | `EIA_API_KEY` |
| 2 | EIA prices via FRED, Federal Reserve Bank of St. Louis | 5 regions and the US | `FRED_API_KEY` |
| Beside these | U.S. Bureau of Labor Statistics (BLS), monthly average prices | 14 more cities, under `metros` | none |

Diesel (`diesel`, all No. 2 diesel) is there for the regions, the US and California, because EIA has no weekly diesel price for cities or
other states. It is asked for by itself, so a problem with it never stops the gas prices.

The file also has an estimate for each state without a weekly price, under `states`. For diesel that is every state but California, Alaska and Hawaii. See [MODEL_REPORT.md](MODEL_REPORT.md) for how good they are,
[DATA_SOURCES.md](DATA_SOURCES.md) for permissions and [MODEL_INTEGRATION.md](MODEL_INTEGRATION.md) for how it all fits together. The BLS data in the file was read on the
date in `blsRead`.

The second source is used only when the first does not answer. If neither does, the file stays as
it was and the run fails. To run the job by hand: Actions, Update gas prices, Run workflow.

This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of
St. Louis. EIA does not endorse it either.

BLS.gov cannot vouch for the data or analyses derived from these data after the data have been
retrieved from BLS.gov.
