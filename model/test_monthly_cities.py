"""Model H: monthly BLS city prices moved to today with EIA's weekly prices, as change 82 of the app does.

In the middle of a month BLS has just published the month before, so a price is 1 to 2 months old when it is used.
"""
import sys

import numpy as np
import pandas as pd

from common import CITY_STATE, METROS, REGION_OF, RESULTS, WEEKLY_STATES, flat, months, monthly, parent_of, scores, table_of, weekly, within


def wider(state):
    return "S" + state if "S" + state in WEEKLY_STATES else REGION_OF[state]


if __name__ == "__main__":
    pd.set_option("display.width", 220, "display.max_columns", 40)
    for fuel in ("regular", "midgrade", "premium"):
        eia, bls = weekly(fuel), monthly(f"monthly-cities-{fuel}")
        by_month = months(eia)
        # 1. against BLS itself, one and two months later
        misses = {}
        for code, (name, state, *_rest) in METROS.items():
            parent = by_month[wider(state)].reindex(bls.index)
            gap = bls[code] - parent
            for old in (1, 2):
                misses.setdefault(f"wider area, {old} old", {})[name] = (parent - bls[code]).where(gap.shift(old).notna())
                misses.setdefault(f"BLS price not moved, {old} old", {})[name] = bls[code].shift(old) - bls[code]
                for w in (1, 2, 3, 6, 12):
                    misses.setdefault(f"H gap of {w} months, {old} old", {})[name] = parent + gap.shift(old).rolling(w).mean() - bls[code]
        for period in ("choose", "final"):
            t = table_of({k: flat(within(pd.DataFrame(v), period)) for k, v in misses.items()})
            t.to_csv(RESULTS / f"monthly-cities-{fuel}-{period}.csv")
            print(f"\n{fuel}, {period}: true price is BLS's own later month\n", t[["n", "mean", "median", "p90", "max", "in10", "in25"]])
        if fuel == "regular":
            cols = {k: pd.DataFrame(misses[k]).pipe(within, "final").abs().mean() * 100 for k in ("wider area, 1 old", "H gap of 1 months, 1 old", "H gap of 3 months, 1 old")}
            print(pd.DataFrame(cols).round(1))
        # 2. against EIA's weekly price of the same city: is a BLS city price closer than the wider area?
        rows = {}
        for code, (name, state, _, _, same) in METROS.items():
            if not same:
                continue
            parent, actual = eia[wider(state)], eia[same]
            gap = (bls[code] - by_month[wider(state)].reindex(bls.index)).dropna()
            known = gap.set_axis(gap.index + pd.DateOffset(months=1, days=14)).reindex(eia.index.union(gap.index + pd.DateOffset(months=1, days=14))).ffill().reindex(eia.index)
            for b in (0, 0.25, 0.5, 0.75, 1):
                rows.setdefault(b, {})[name] = parent + b * known - actual
        both = lambda p: pd.DataFrame({b: within(pd.DataFrame(v), p).abs().mean() * 100 for b, v in rows.items()})
        for period in ("choose", "final"):
            t = both(period)
            t.loc["AVERAGE"] = t.mean()
            print(f"\n{fuel}, {period}: true price is EIA's weekly city price, by share of the BLS gap used\n", t.round(1))
            t.to_csv(RESULTS / f"bls-share-{fuel}-{period}.csv")
