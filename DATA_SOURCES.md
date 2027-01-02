# Data sources and permissions

Reviewed December 27, 2026, by reading the pages linked here. This is not legal advice.

| Data | Where | Permission | Used in |
|---|---|---|---|
| Weekly retail gasoline prices (form EIA-878), 29 areas, 3 grades | https://www.eia.gov/dnav/pet/pet_pri_gnd_dcus_nus_w.htm and the EIA API | US government work, public domain. Name EIA and the date | `prices.json`, all tests |
| Weekly retail diesel prices (form EIA-888), 5 regions, the 3 parts of the East Coast, the West Coast without California, California and the US | https://www.eia.gov/dnav/pet/pet_pri_gnd_dcus_nus_w.htm and the EIA API | The same | `diesel` in `prices.json` |
| State gasoline taxes and fees, twice a year | https://www.eia.gov/petroleum/marketing/monthly/xls/fueltaxes.xlsx | The same | `state-facts.json` |
| State diesel taxes and fees, the same file, and Table EN1 of the Petroleum Marketing Monthly, 2004 to 2010 | https://www.eia.gov/petroleum/marketing/monthly/archive/ | The same | `state-facts.json`, tests |
| Monthly diesel prices through retail outlets before tax, 23 states, to February 2011 | https://www.eia.gov/dnav/pet/xls/PET_PRI_DIST_A_EPD2D_PTC_DPGAL_M.xls | The same | Tests only |
| Highway diesel sold by state, to 2020 | https://www.eia.gov/dnav/pet/xls/PET_CONS_821USE_A_EPD2D_VHN_MGAL_A.xls | The same | Weights in `state-facts.json`, tests |
| State Energy Data System, yearly prices and spending (MGTCD, MGTCV) | https://www.eia.gov/state/seds/ | The same | Gallons for weights in `state-facts.json`. Its prices are only in tests |
| Weekly gasoline stocks and refinery use | https://www.eia.gov/dnav/pet/pet_sum_sndw_dcus_nus_w.htm | The same | Tests only |
| Monthly average prices, 23 metros, series APU + area + 74714, 74715, 74716 | https://api.bls.gov/publicAPI/v1/ | "In the public domain" except photographs and illustrations, https://www.bls.gov/bls/linksite.htm | `metros` and `states` in `prices.json`, tests |
| EIA prices through FRED | https://fred.stlouisfed.org/ | As before, see README.md | Backup |

**What they ask for**

- EIA, https://www.eia.gov/about/copyrights_reuse.php and https://www.eia.gov/opendata/terms-of-service.php: name EIA as the source, don't use its logo,
  don't suggest it endorses the app, and don't present changed numbers as EIA's. The app calls the new numbers estimates, made from EIA and BLS data.
- BLS, https://www.bls.gov/developers/termsOfService.htm: give the date the data was read, and say that BLS cannot vouch for data or analyses after
  they were retrieved. That sentence is in README.md and in the app's credits, and the date is `blsRead` in `prices.json`.
- Storing, retraining, combining and selling an app with them: nothing on these pages forbids it, and public domain works carry no such limits.

**When they come out**

| Data | Time |
|---|---|
| EIA weekly prices | Monday about 5 PM Eastern, Tuesday after a holiday |
| BLS month | About the 10th to 15th of the next month |
| EIA taxes | For January 1 and July 1, a few weeks later |
| SEDS | Late June, for the year before last. Next: June 25, 2027 |

**Left out because the license is not clear**

- Oil and wholesale gasoline spot prices on eia.gov. EIA says they are "republished by EIA with permission" from Refinitiv
  (https://www.eia.gov/todayinenergy/prices.php). That permission is EIA's, not ours. Nothing was trained or tested on them.
- New York State's weekly regional prices, used in this project's earlier income test. Where they come from was not checked, so they are not used here.
- AAA, GasBuddy, CollectAPI, Google Places, Costco and Sam's Club copies, HERE, INRIX, xavvy, OPIS and TomTom: not used anywhere in this work.

**Open point**

- Since July 2021 BLS gets its gasoline prices from a "crowdsourced" company that it does not name
  (https://www.bls.gov/cpi/additional-resources/case-study-gasoline-price-data.htm). The averages are BLS's own publications, and BLS says the company's
  terms don't limit releasing them. That supports using the averages. A lawyer should confirm it before the App Store launch.

## What the files hold

| File | Contents found |
|---|---|
| PET_PRI_GND_A_EPMR (regular) | 29 areas. US from August 20, 1990 (6 weeks missing in 1990 to 1991), 7 regions from 1992 or 1993, West Coast without California from 1998, states and cities from 2000 or 2003, to December 21, 2026. 42,793 prices |
| PET_PRI_GND_A_EPM0 (all grades) | The same areas, from April 5, 1993. 42,427 prices. The .xls and .xlsx copies hold the same release |
| PET_PRI_GND_A_EPMM and EPMP (mid-grade, premium) | Downloaded for this work. From November 28, 1994. 41,651 and 41,652 prices |
| pr_all.csv | SEDS prices in dollars per million Btu, 50 states, DC and the US, 1970 to 2024. MGTCD is motor gasoline, all sectors and grades, with federal and state fuel taxes, without sales or local taxes |
| pr_ex_mg.xlsx | The same MGTCD prices (no difference at all), and spending |

No duplicate weeks. One missing week each in Houston and Miami. SEDS is one yearly average of all grades, so it can't be compared directly with a weekly regular price.
