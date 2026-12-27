# gas-prices

Weekly average prices of regular, mid-grade and premium gas for US cities, states and regions, copied to `prices.json` by a
scheduled job (Monday, Tuesday and Wednesday evenings).

| Order | Source | Covers | Key (repository secret) |
|---|---|---|---|
| 1 | U.S. Energy Information Administration (EIA) | 10 cities, 9 states, all regions | `EIA_API_KEY` |
| 2 | EIA prices via FRED, Federal Reserve Bank of St. Louis | 5 regions and the US | `FRED_API_KEY` |

The second source is used only when the first does not answer. If neither does, the file stays as
it was and the run fails. To run the job by hand: Actions, Update gas prices, Run workflow.

This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of
St. Louis. EIA does not endorse it either.

`places-tools/` makes the place and address lists for the Gas Fund app. See [its README](places-tools/README.md).
