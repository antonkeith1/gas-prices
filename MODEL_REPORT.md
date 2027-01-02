# Gas price estimates: what was tested and what won

December 27, 2026, diesel added January 2, 2027. Model version 1.1.0. Every number here comes from a script in `model/`, and its output is in `model/results/`.
All misses are averages of (estimate minus true price) without the sign, in cents a gallon.

## In short

| Question | Answer |
|---|---|
| A place whose own price is published | Use that price. Nothing beats it. |
| A state without a weekly price, with a city that has one (AZ, GA, IL, MD, MI, MO, PA, DC) | **New rule.** Half way between the region and that city. On 8 states with their own price hidden: 10.2 to 5.7 cents (2024 to 2026). |
| Any other state without a weekly price (32) | **New rule.** The region, plus half of the difference in gas taxes. Small gain: 12.5 to 10.6 cents at 16 places. |
| Diesel, every state but California, Alaska and Hawaii | **New rule.** The region plus all of the difference in diesel taxes. 8.7 to 5.7 cents at 22 states, on prices from 2008 to 2011. |
| Alaska and Hawaii | The region plus the whole gap of Anchorage or Honolulu. Could not be tested away from those two cities, so no range is shown. |
| A city or state whose newest week is missing | **New.** Its last price, moved by the wider area. 12.3 to 5.0 cents when 4 weeks late. The app used the region before. |
| The user's own pump price moved by the area's change | Kept as it is. It is the best of the ways tested. |
| Price in 1 or 2 weeks | Beats "no change" by 1 to 1.5 cents on average, but not in Denver or Colorado. **Not turned on.** |
| Price in 4 weeks | Gain not certain. Rejected. |

Not solved: no source used here has prices for a town or a station. Jackson, Wyoming gets the Rocky Mountain average less 4 cents,
because that is all the evidence supports.

## Data and periods

EIA weekly prices (29 areas, regular from 1990, mid-grade and premium from 1994, to December 21, 2026), BLS monthly prices (23 metros, 2008
or 2018 to November 2026), EIA state gas taxes (twice a year, 2015 to July 2026) and EIA yearly state prices (SEDS, 1970 to 2024). Details in
DATA_SOURCES.md. The 1,508 regular prices in the live file all match EIA's workbook.

| Period | Dates | Used for |
|---|---|---|
| Older | June 2003 to May 20, 2018 | Reported only. EIA changed its survey in May 2018 |
| Choosing | May 21, 2018 to 2023 | Picking windows, shares and models |
| Final | 2024 to December 21, 2026 | The accuracy numbers |

**The final period is not untouched.** Shares and windows were picked on the choosing period, but final scores were visible while the rules were
being built. The first fully independent test is the weeks after December 21, 2026.

Delays are built in: taxes are used 2 months after their date, SEDS 18 months after its year, BLS months from the 15th of the next month,
stocks from the Monday after they come out. EIA's files hold today's version of old prices. Later corrections can't be seen in them.

## Earlier numbers, checked again

| Reported before | Found here |
|---|---|
| Wider area as it is: 11.67 | 12.06 over the last 104 weeks, 12.48 over the last 52, 7.72 since 2003 |
| Four week gap: 3.63 | 3.69 over 104 weeks |
| Four week ratio: 3.65 | 3.74 |
| Fixed ratio: 6.36 | 8.37 with everything known up to each week. The earlier window is not known |
| No change, 1, 2, 4 weeks, all areas: 11.2, 20.0, 35.1 | 11.0, 19.7, 34.6 |
| Denver: 16.9, 29.5, 46.0 | 16.6, 29.1, 45.8 |

The 3.6 cents is real, but only for places that had a price of their own a week earlier. It says nothing about Wyoming.

## Places that had a price until recently (`test_known_places.py`)

Regular, 19 cities and states, final period, 2,859 prices. "Late" is how many weeks ago the place's last price was.

| Model | 1 late | 4 late | 13 late | 52 late |
|---|---|---|---|---|
| A. Wider area as it is | 12.3 | 12.3 | 12.3 | 12.2 |
| Last price, not moved | 8.0 | 19.4 | 36.7 | 45.9 |
| **D. Last price moved by the wider area** (1 week gap) | **3.2** | **5.0** | 6.6 | 6.7 |
| D. 4 week gap | 3.6 | 4.9 | 6.3 | 6.3 |
| D. 52 week gap | 5.0 | 5.1 | 5.3 | 5.6 |
| E. Ratio, 1 week | 3.2 | 5.0 | 6.7 | 6.9 |
| F. Weighted gap, half life 2 weeks | 3.4 | 4.7 | 6.1 | 6.1 |
| G. 4 week gap with season | 3.6 | 5.1 | 6.7 | 7.3 |
| B. Gap, all history | 9.1 | 9.1 | 9.1 | 9.2 |

- Adding cents and multiplying are equally good, so adding stays. Season makes it worse.
- "Last price moved by the wider area" is the app's own formula for the user's pump price, which is why that is kept.

## Places that never had a price (`test_unseen_places.py`, `test_state_rules.py`, `test_final_rules.py`)

Each state was hidden with its city and estimated from the rest.

**City rule**, weekly, 8 states (CO, FL, MA, MN, NY, OH, TX, WA), 1,248 prices in the final period:

| Final period | Region now | City rule | Whole city gap | Tax rule |
|---|---|---|---|---|
| Regular, average | 10.2 | **5.7** | 10.4 | 8.5 |
| Regular, within 10 cents | 68% | **87%** | 65% | 70% |
| Mid-grade | 10.2 | **6.8** | 10.7 | 7.4 |
| Premium | 10.4 | **7.3** | 11.4 | 9.4 |

It also won for each kind of gas in the choosing period (regular 6.5 to 5.1). How sure: gain 4.6 cents, 95% range over states 0.0 to 11.7.
Washington gives most of it (33.5 to 5.3). Without Washington the gain is about 1 cent, and Massachusetts and New York got slightly worse.
Illinois has no state price to check against, so there the rule is carried over, not proven.

**Tax rule**, regular, 16 places outside Alaska and Hawaii, monthly:

| | Region now | Half of the tax gap | 95% range of the gain over places |
|---|---|---|---|
| Choosing period | 10.3 | 8.6 | 0.2 to 3.2 |
| Final period | 12.5 | 10.6 | -0.3 to 4.5 |
| 40 other states, EIA's full survey, 2008 to 2010 | 5.60 | 4.64 | 0.1 to 1.9 |

The last row is the reason to use it. Those are real surveyed prices in 40 states without a weekly price today. The tax table is from 2015, which can
only blur the result. All of the tax gap is no better than none there, so half is used. It is a small gain, and at 5 of the 16 places it is worse
(Philadelphia most, 3.6 to 9.8).

**Tried and left out**

| Idea | Result |
|---|---|
| Yearly state prices, SEDS (model I) | Rejected. EIA's notes say that since 2011 states without a weekly price are only moved along with their region, so SEDS holds no news about them. All of the gap made BLS places worse: 17.3 to 23.9 |
| Closest known places, by distance (J) | Rejected. 200 miles changes nothing, 400 miles makes it worse (13.6 to 18.2) |
| Region without the states that publish | Rejected. No gain (13.6 and 13.6) |
| City rule and tax rule together (K) | 5.4 against 5.7 for regular, 7.4 against 7.3 for premium. Not worth a second rule |
| Household income | Not tested again. The 2024 test missed by 51 cents, the region by 17 |
| Oil and wholesale gasoline prices | Not used: the license is not clear, see DATA_SOURCES.md |
| Tourism, population, station density, distance to pipelines | Not tested. 16 places are too few to tell a real effect from chance |

## Monthly city prices (`test_monthly_cities.py`)

Moving the last BLS month by EIA's weekly prices (model H, in the app since change 82): 16.2 to 5.0 cents one month later, 6.7 two months later,
almost the same for all three kinds of gas. A longer average of the gap is not better.

BLS and EIA don't agree on the same city. BLS is on average 17 cents higher in Los Angeles, 13 in San Francisco, 11 in New York, and within 3 in Boston,
Chicago, Denver, Houston and Seattle. So a BLS city price is right to about 20 cents by EIA's measure, and that is the range shown.

## The 40 mile rule (`test_city_distance.py`)

Kept. The closest metros that can test it are 49 to 225 miles from an EIA city, and there the state or region is as good or better at most of them.
Inside 40 miles there is one pair, Washington and Baltimore (35 miles), where the city wins: 9.4 to 5.6. A 10, 20 or 30 mile rule can't be told apart
with this data. **Nothing here shows how close Denver's average is to Boulder's pumps.** A price can jump when someone crosses the 40 mile line, or a
state line near a city. The user's own price doesn't, because it stays with the area it started in.

## Diesel (`test_diesel_states.py`)

EIA has weekly diesel prices only for regions and California. Its monthly prices for 23 states end in February 2011, and nothing newer was found that is
free and allowed. They leave taxes out, so each year's taxes were added back. Alaska is counted apart.

| 22 states, average miss | Region | Half of the tax gap | All of it |
|---|---|---|---|
| Choosing, 2004 to 2007 | 7.6 | 6.0 | **4.9** |
| Final, 2008 to February 2011 | 8.7 | 6.7 | **5.7** |
| Final, within 10 cents | 65% | 75% | **85%** |

- Gain 3.0 cents, 95% range over states 1.1 to 5.0. Better at 16 of 22. Illinois 20.7 to 8.4, New Jersey 20.3 to 8.4, New Hampshire 16.7 to 8.2.
- Worse at 6, Pennsylvania most (4.2 to 12.0), then Connecticut (5.6 to 8.5).
- Alaska got worse (32 to 37), and EIA's diesel survey leaves out Alaska and Hawaii. Both keep the West Coast's price, which is only a rough guess there.
- No range is given. The proof is 16 years old, and diesel moved 11 to 19 cents a week in 2026.
- Before December 2011 the West Coast without California is worked out from the whole West Coast and California.
- EIA's tax total leaves out New York's prepaid sales tax. 17.5 cents are added from its note (`NOT_IN_DIESEL_TAX` in `common.py`).
- Costs that are not in the tax table, such as Washington's and Oregon's carbon and fuel programs, are not in the estimate.

## Forecasts (`test_forecasts.py`, `check_forecast.py`)

15 models, fitted again each January on what was known. Regular, 29 areas, final period:

| Weeks ahead | No change | Best simple model | 95% range of the gain | Better at |
|---|---|---|---|---|
| 1 | 7.2 | 6.1 | 0.4 to 1.8 | 28 of 29 areas |
| 2 | 11.4 | 9.9 | 0.5 to 2.8 | 28 of 29 areas |
| 4 | 18.6 | 17.2 | -0.4 to 3.3 | 26 of 29 areas |

The model uses the area's last two changes, the US's last two, the wider area's last one, and how far the area is above or below its usual gap.
Mid-grade and premium look the same. More complicated models, including boosted trees, are not better at 1 and 2 weeks. "Same change again"
is worse than no change (8.2 at 1 week). Stocks and refinery use add nothing.

When it says a move of 5 cents or more next week (22% of the time), the direction is right 82% of the time. But in Denver it is **worse** than no change at
all three distances (0.4, 0.6 and 1.8 cents), and Colorado is no better than even at 1 and 2 weeks. A nominal 90% range held only 87%.

It is not turned on: a cent a gallon is about 10 cents a tank, and it fails in the app's home market. The code is ready if a "wait or fill up now" hint
is wanted for other places.

## Ranges

A range is 9 of 10 past misses at known places. To check it, each place was given the range made from all the others:

| | Regular | Mid-grade | Premium | Held at the place left out, on average |
|---|---|---|---|---|
| City rule | 12 cents | 14 | 15 | 88 to 89% |
| Tax rule | 22 | 25 | 29 | 88 to 89% |
| Monthly city | 21 | 18 | 19 | Taken from all places, not checked this way |

That average hides bad places: the tax rule's range held 25% of the time for Chicago and 60% for Phoenix, and the city rule's 63% for Colorado.
The range is for the average of an area. How far one station is from that average is not known.

## Where it is most wrong

| Place | Why, as far as the data shows |
|---|---|
| Honolulu (67 cents from the region) | Island supply. Uses its own BLS price |
| Chicago (46) | Far over its region. Illinois' taxes explain about 28 cents, city taxes are not in EIA's table |
| Washington state, Seattle (34, 22) | Taxes explain about 22 cents |
| Phoenix (29) | Far under its region, taxes about 14 cents |
| Ohio (10 to 17 from week to week) | Prices jump and slide. Even a price one week old misses by 17 |
| Colorado (14) | Under its region since 2018. Denver's own price covers the Front Range |

Mountain and rural towns, Bethel and the neighbor islands: no data, so nothing can be said about how wrong the estimate is.
