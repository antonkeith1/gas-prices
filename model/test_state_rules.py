"""States without a weekly price, in more depth: how much of the tax difference to use, and if one city can stand for its state.

Alaska and Hawaii are left out here: they are not on the mainland's pipelines, and the app uses Anchorage and Honolulu.
"""
import numpy as np
import pandas as pd

from common import CITY_STATE, METROS, PERIODS, REGION_OF, REGION_STATES, RESULTS, scores, within
from test_unseen_places import CITY_SPOT, SPOT, World

STEPS = [0, 0.25, 0.4, 0.5, 0.6, 0.75, 1]


def city_of(state, world):
    """Monthly gap between the state's city and its region, as it is known in the month after (BLS comes out mid-month)."""
    region = world.eia[REGION_OF[state]]
    found = [world.bls[c].reindex(region.index) - region for c, m in METROS.items() if m[1] == state]
    return sum(found) / len(found) if found else None


if __name__ == "__main__":
    pd.set_option("display.width", 220, "display.max_columns", 40, "display.max_rows", 200)
    w = World()
    places = {s[1:]: (s[1:], w.eia[s]) for s in SPOT if s != "SCA"} | {"Chicago": ("IL", w.eia["YORD"])}
    places |= {m[0]: (m[1], w.bls[c].reindex(w.eia.index)) for c, m in METROS.items() if m[1] in "PA MI MO DC GA MD AZ".split()}

    def tax_gap(state):
        members = REGION_STATES[REGION_OF[state]].split()
        return w.tax[state] - w.mean_over(w.tax, members)

    miss = {(b, p): w.eia[REGION_OF[s]] + b * tax_gap(s) - actual for p, (s, actual) in places.items() for b in STEPS}
    for period in ("choose", "final"):
        t = pd.DataFrame({b: {p: within(miss[(b, p)], period).abs().mean() * 100 for p in places} for b in STEPS})
        t.loc["AVERAGE"] = t.mean()
        t.loc["MEDIAN PLACE"] = t.iloc[:-1].median()
        t["tax gap"] = pd.Series({p: within(tax_gap(s), period).mean() * 100 for p, (s, _) in places.items()})
        print(f"\nShare of the tax gap used, {period} (average miss, cents)\n", t.round(1))
        t.to_csv(RESULTS / f"tax-share-{period}.csv")
    # each place gets the share that was best for all the other places
    rows = {}
    for p in places:
        others = {b: np.mean([within(miss[(b, q)], "choose").abs().mean() for q in places if q != p]) for b in STEPS}
        best = min(others, key=others.get)
        rows[p] = {"share": best, "region": within(miss[(0, p)], "final").abs().mean() * 100, "with tax": within(miss[(best, p)], "final").abs().mean() * 100}
    t = pd.DataFrame(rows).T
    gain = (t["region"] - t["with tax"]).to_numpy()
    rng = np.random.default_rng(1)
    draws = gain[rng.integers(0, len(gain), (5000, len(gain)))].mean(axis=1)
    print("\nEach place left out of the choice, scored on the final period\n", t.round(2), f"\naverage {t['region'].mean():.1f} -> {t['with tax'].mean():.1f}, gain {gain.mean():.1f}, 95% range over places {np.quantile(draws, [.025, .975]).round(1)}, better at {(gain > 0).sum()} of {len(gain)}")

    print("\nCan one city stand for its state? Truth: EIA's state price. City: BLS, gap of last month")
    rows = {}
    for s in ["CO", "FL", "MA", "MN", "NY", "OH", "TX", "WA", "CA"]:
        region, actual = w.eia[REGION_OF[s] if s != "CA" else "R50"], w.eia["S" + s]
        eia_city = next((w.eia[c] - region for c, st in CITY_STATE.items() if st == s), None)
        gap = city_of(s, w) if s != "CA" else None
        for period in ("choose", "final"):
            row = {"region": region - actual, "region + 0.5 tax": region + 0.5 * tax_gap(s) - actual, "region + tax": region + tax_gap(s) - actual}
            for b in (0.5, 0.75, 1):
                if gap is not None:
                    row[f"BLS city {b}"] = region + b * gap.shift(1) - actual
                    row[f"BLS city {b} + half tax"] = region + 0.5 * tax_gap(s) + b * (gap - 0.5 * tax_gap(s)).shift(1) - actual
                if eia_city is not None:
                    row[f"EIA city {b}"] = region + b * eia_city.shift(1) - actual
            rows[(period, s)] = {k: within(v, period).abs().mean() * 100 for k, v in row.items()}
    t = pd.DataFrame(rows).T
    print(t.round(1))
    print(t.drop(index="CA", level=1).groupby(level=0).mean().round(1))
    t.to_csv(RESULTS / "city-for-state.csv")

    print("\nMetros in the same state: a metro's own state average, against the other metro (last month's gap to the state)")
    for a, b in [("S35D", "S35B"), ("S35B", "S35D"), ("S37A", "S37B"), ("S37B", "S37A"), ("S49C", "S49A"), ("S49E", "S49A"), ("S49E", "S49C"), ("S49B", "S49A")]:
        state = w.eia["S" + METROS[a][1]]
        actual = w.bls[a].reindex(state.index)
        print(METROS[a][0], "from", METROS[b][0], {p: (round(scores(within(state - actual, p))["mean"], 1), round(scores(within(state + (w.bls[b].reindex(state.index) - state).shift(1) - actual, p))["mean"], 1)) for p in ("choose", "final")})
