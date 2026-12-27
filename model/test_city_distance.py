"""Is the closest EIA city a better guess than the state or region average, and does that depend on distance?

Only metros with a BLS price and no EIA price can answer this, so there are 14 of them, none within 40 miles of an EIA city.
Washington and Baltimore (35 miles) are the only close pair, and there both prices are from BLS.
"""
import numpy as np
import pandas as pd

from common import METROS, REGION_OF, RESULTS, WEEKLY_STATES, months, monthly, weekly, within
from test_unseen_places import CITY_SPOT, miles

if __name__ == "__main__":
    eia, bls = months(weekly()), monthly("monthly-cities-regular").loc["2018-06":]
    eia = eia.reindex(bls.index)
    rows = {}
    for code, (name, state, lat, lon, same) in METROS.items():
        if same:
            continue
        near = min(CITY_SPOT, key=lambda c: miles((lat, lon), CITY_SPOT[c]))
        wide = eia["S" + state if "S" + state in WEEKLY_STATES else REGION_OF[state]]
        r = {"closest": near, "miles": round(miles((lat, lon), CITY_SPOT[near])), "same state": METROS[next(c for c, m in METROS.items() if m[4] == near)][1] == state}
        for p in ("choose", "final"):
            r[f"city {p}"] = within(eia[near] - bls[code], p).abs().mean() * 100
            r[f"state or region {p}"] = within(wide - bls[code], p).abs().mean() * 100
            r[f"halfway {p}"] = within((eia[near] + wide) / 2 - bls[code], p).abs().mean() * 100
        rows[name] = r
    t = pd.DataFrame(rows).T.sort_values("miles")
    t.to_csv(RESULTS / "city-distance.csv")
    pd.set_option("display.width", 220, "display.max_columns", 20)
    print(t.map(lambda x: round(x, 1) if isinstance(x, float) else x))
    a, b = bls["S35A"], bls["S35E"]
    for p in ("choose", "final"):
        print(p, "Baltimore from Washington:", round(within(a - b, p).abs().mean() * 100, 1), "| from the region:", round(within(eia["R1Y"] - b, p).abs().mean() * 100, 1), "| Washington from the region:", round(within(eia["R1Y"] - a, p).abs().mean() * 100, 1))
    # the range for a monthly city price: judged by BLS (2 months old) and by EIA (same city), the wider of the two
    for fuel in ("regular", "midgrade", "premium"):
        e, m = weekly(fuel), monthly(f"monthly-cities-{fuel}")
        em = months(e)
        own, other = [], []
        for code, (name, state, _, _, same) in METROS.items():
            if name in ("Honolulu", "Anchorage"):
                continue
            wide = "S" + state if "S" + state in WEEKLY_STATES else REGION_OF[state]
            gap = m[code] - em[wide].reindex(m.index)
            own.append((gap.shift(2) - gap).loc["2018-06":].abs())
            if same:
                g = gap.set_axis(gap.index + pd.DateOffset(months=1, days=14))
                g = g.reindex(e.index.union(g.index)).ffill().reindex(e.index)
                other.append((e[wide] + g - e[same]).loc["2018-08":].abs())
        print(fuel, "monthly city, 90% within (cents): judged by BLS", round(pd.concat(own).quantile(0.9) * 100, 1), "| judged by EIA", round(pd.concat(other).quantile(0.9) * 100, 1))
