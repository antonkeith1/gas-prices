"""Diesel: is a state's price closer to its region's weekly average, or to that average plus its tax gap?

The real prices are EIA's monthly state averages through retail outlets, which end in February 2011 and leave taxes out. Each state's taxes of
that year are added back. The share of the gap was picked on 2004 to 2007 and checked on 2008 to February 2011.
"""
import numpy as np
import pandas as pd

from common import HERE, REGION_OF, RESULTS

DATA = HERE / "data"
FEDERAL = 0.244
SALES = {"IL": 0.0625, "IN": 0.07, "MI": 0.06, "CA": 0.0825, "GA": 0.04, "HI": 0.04}  # shares of the price, from the notes under Table EN1
EXTRA = {"NJ": 0.04, "NY": 0.08}  # dollars, from the same notes
SHARES = (0, 0.25, 0.5, 0.75, 1)

week = pd.read_csv(DATA / "weekly-diesel.csv", index_col="week", parse_dates=True)
region = week.groupby(week.index.strftime("%Y-%m")).mean()
before_tax = pd.read_csv(DATA / "monthly-diesel-before-tax.csv", index_col="month")
excise = pd.read_csv(DATA / "diesel-taxes-2004-2010.csv", index_col="year") / 100
sold = pd.read_csv(DATA / "diesel-gallons.csv", index_col="year")
gallons = sold.loc[2004:2010].mean()

# EIA has the West Coast without California only from December 2011. Before, it is worked out from the whole and California
share = sold.loc[2008:2010, "CA"].sum() / sold.loc[2008:2010, [s for s, r in REGION_OF.items() if r in ("R50", "R5XCA")]].sum().sum()
region["R5XCA"] = region.R5XCA.fillna((region.R50 - share * region.SCA) / (1 - share))


def tax(state, year, price):
    return excise.loc[min(year, 2010), state] + EXTRA.get(state, 0) + SALES.get(state, 0) * (price + FEDERAL)


rows = []
for month, prices in before_tax.iterrows():
    year = int(month[:4])
    for column, price in prices.filter(like="S").dropna().items():
        state = column[1:]
        if state not in REGION_OF:  # NUS and the like
            continue
        members = [s for s in REGION_OF if REGION_OF[s] == REGION_OF[state]]
        here = [tax(s, year, prices.NUS) for s in members]
        gap = tax(state, year, prices.NUS) - np.average(here, weights=gallons[members])
        real = price + FEDERAL + tax(state, year, price)
        rows.append({"state": state, "month": month, "miss": (region.loc[month, REGION_OF[state]] - real) * 100, "gap": gap * 100})
all_rows = pd.DataFrame(rows)
mainland = all_rows[all_rows.state != "AK"]

for name, part in {"choose, 2004 to 2007": mainland[mainland.month < "2008"], "final, 2008 to February 2011": mainland[mainland.month >= "2008"]}.items():
    print(f"\n{name}: {len(part)} prices, {part.state.nunique()} states. Cents a gallon")
    print(pd.DataFrame({k: {"average miss": (m := part.miss + k * part.gap).abs().mean(), "within 10 (%)": (m.abs() <= 10).mean() * 100,
                            "worst state": m.groupby(part.state).mean().abs().max()} for k in SHARES}).T.rename_axis("share of the tax gap").round(1).to_string())

table = part.assign(fixed=part.miss + part.gap).groupby("state").agg(
    signed_region=("miss", "mean"), signed_tax=("fixed", "mean"), miss_region=("miss", lambda m: m.abs().mean()), miss_tax=("fixed", lambda m: m.abs().mean()), tax_gap=("gap", "mean"))
gain = table.miss_region - table.miss_tax
drawn = np.random.default_rng(1).choice(gain, (4000, len(gain))).mean(axis=1)
print(f"\nGain of the full gap: {gain.mean():.1f} cents, 95% range over states {np.quantile(drawn, 0.025):.1f} to {np.quantile(drawn, 0.975):.1f}. Better in {(gain > 0).sum()} of {len(gain)}")
print(f"Correlation of the tax gap and the region's miss: {table.tax_gap.corr(table.signed_region):.2f}")
print("\nFinal period by state. signed: estimate minus real\n" + table.sort_values("miss_region", ascending=False).round(1).to_string())
table.round(2).to_csv(RESULTS / "diesel-states.csv")
alaska = all_rows[all_rows.state == "AK"]
print(f"\nAlaska, region as it is: {alaska.miss.min():.0f} to {alaska.miss.max():.0f}, average miss {alaska.miss.abs().mean():.0f}, with the tax gap {(alaska.miss + alaska.gap).abs().mean():.0f}")
