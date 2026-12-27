"""Places that never had a price of their own. Every place is estimated as if its own prices (and its state's) did not exist.

Two sets of true prices, always kept apart:
  EIA   the 9 states with a weekly EIA price, and Chicago. Each state is hidden together with its city.
  BLS   metros in states without a weekly EIA price. BLS measures differently from EIA (see "same city" below).
Models I (annual state prices), J (neighbors) and two that were not on the list: state fuel taxes, and the region's
price with the states that publish taken out of it. All prices are averages of a calendar month.
"""
import sys

import numpy as np
import pandas as pd

from common import CITY_STATE, METROS, REGION_OF, REGION_STATES, RESULTS, WEEKLY_STATES, block_ci, flat, monthly, months, scores, table_of, weekly, within

SPOT = {"SCA": (36.5, -119.5), "SCO": (39.3, -105), "SFL": (28, -82), "SMA": (42.3, -71.5), "SMN": (45, -93.8), "SNY": (41.5, -74.5), "SOH": (40.2, -82.7), "STX": (31, -97.5), "SWA": (47.4, -121.7)}
CITY_SPOT = {m[4]: (m[2], m[3]) for m in METROS.values() if m[4]}


def miles(a, b):
    la, lo, lb, lp = np.radians([a[0], a[1], b[0], b[1]])
    return 3959 * 2 * np.arcsin(np.sqrt(np.sin((lb - la) / 2) ** 2 + np.cos(la) * np.cos(lb) * np.sin((lp - lo) / 2) ** 2))


class World:
    def __init__(self, fuel="regular"):
        self.eia = months(weekly(fuel)).loc["2015":]
        self.bls = monthly(f"monthly-cities-{fuel}")
        when = self.eia.index
        tax = monthly("state-taxes")
        # EIA's table for January is out in late January or February: used from two months later
        self.tax = tax.set_axis(tax.index + pd.DateOffset(months=2)).reindex(when, method="ffill")
        price, spent = (pd.read_csv(f"data/seds-{x}.csv", index_col="year") for x in ("price", "spent"))
        gallons = spent / price
        # a year of SEDS comes out in late June, 18 months after it ends: used from July
        dates = pd.to_datetime([f"{y + 2}-07-01" for y in price.index])
        self.seds = (price * 0.1203).set_axis(dates).reindex(when, method="ffill")  # dollars a gallon
        # weights: gallons sold in each state
        self.gallons = gallons.set_axis(dates).reindex(when, method="ffill")

    def region_of(self, state):
        return REGION_OF[state]

    def mean_over(self, table, states):
        w = self.gallons[states]
        return (table[states] * w).sum(axis=1) / w.sum(axis=1)

    def rest_of_region(self, state):
        """The region's price without the states that publish their own (except the hidden one), and who is left."""
        region = REGION_OF[state]
        members = REGION_STATES[region].split()
        known = [s for s in members if "S" + s in self.eia and s != state and "S" + s in WEEKLY_STATES]
        w = self.gallons[members]
        total = self.eia[region] * w.sum(axis=1) - sum(self.eia["S" + s] * w[s] for s in known)
        left = [s for s in members if s not in known]
        return total / w[left].sum(axis=1), left

    def neighbors(self, spot, state, hide, far, power=1):
        """How the known places around differ from their own regions, closer ones counting more."""
        parts, weights = [], []
        for code, at in {**SPOT, **CITY_SPOT}.items():
            its_state = CITY_STATE.get(code) or code[1:]
            away = miles(spot, at)
            if its_state in hide or away > far:
                continue
            parts.append(self.eia[code] - self.eia[REGION_OF[its_state]])
            weights.append(1 / max(away, 20) ** power)
        if not parts:
            return 0
        return sum(p * w for p, w in zip(parts, weights)) / (sum(weights) + 1 / far ** power)  # pulled toward no difference

    def estimates(self, state, spot):
        region, members = self.eia[REGION_OF[state]], REGION_STATES[REGION_OF[state]].split()
        rest, left = self.rest_of_region(state)
        tax_gap = self.tax[state] - self.mean_over(self.tax, members)
        tax_gap_left = self.tax[state] - self.mean_over(self.tax, left)
        seds_gap = self.seds[state] - self.mean_over(self.seds, members)
        seds_gap_left = self.seds[state] - self.mean_over(self.seds, left)
        seds3 = self.seds.rolling(36, min_periods=12).mean()
        seds3_gap = seds3[state] - self.mean_over(seds3, members)
        ratio = self.seds[state] / self.mean_over(self.seds, members)
        # SEDS without tax, plus today's tax: keeps old tax rates out of the state's difference
        tax_then = self.tax.shift(30).bfill()
        untaxed_gap = (seds_gap - (tax_then[state] - self.mean_over(tax_then, members)))
        out = {"A region": region, "Rest of region": rest}
        for b in (0.5, 0.75, 1):
            out[f"Tax {b}"] = region + b * tax_gap
            out[f"Rest + tax {b}"] = rest + b * tax_gap_left
        for b in (0.25, 0.5, 0.75, 1):
            out[f"I SEDS {b}"] = region + b * seds_gap
        out["I SEDS 3 years 0.5"] = region + 0.5 * seds3_gap
        out["I SEDS ratio"] = region * ratio
        out["Rest + SEDS 0.5"] = rest + 0.5 * seds_gap_left
        out["Rest + SEDS 1"] = rest + seds_gap_left
        out["Tax 1 + untaxed SEDS 0.5"] = region + tax_gap + 0.5 * untaxed_gap
        out["Tax 0.5 + SEDS 0.5"] = region + 0.5 * tax_gap + 0.5 * seds_gap
        for far in (200, 400, 800):
            out[f"J neighbors {far} mi"] = region + self.neighbors(spot, state, {state}, far)
        return out


def run(world):
    """{set: {model: table of misses, one column a place}}"""
    truth = {"EIA": {}, "BLS": {}}
    for s in WEEKLY_STATES:
        if s != "SCA":  # the region without California is EIA's own number, so California is never estimated from it
            truth["EIA"][s] = (s[1:], SPOT[s], world.eia[s])
    truth["EIA"]["YORD"] = ("IL", CITY_SPOT["YORD"], world.eia["YORD"])
    for code, (name, state, lat, lon, same) in METROS.items():
        if "S" + state not in WEEKLY_STATES and not same:
            truth["BLS"][name] = (state, (lat, lon), world.bls[code].reindex(world.eia.index))
    out = {}
    for kind, places in truth.items():
        for place, (state, spot, actual) in places.items():
            for model, est in world.estimates(state, spot).items():
                out.setdefault(kind, {}).setdefault(model, {})[place] = est - actual
    return {k: {m: pd.DataFrame(t) for m, t in v.items()} for k, v in out.items()}


if __name__ == "__main__":
    pd.set_option("display.width", 220, "display.max_columns", 40, "display.max_rows", 200)
    fuel = sys.argv[1] if len(sys.argv) > 1 else "regular"
    world = World(fuel)
    same = pd.DataFrame({m[0]: world.bls[c].reindex(world.eia.index) - world.eia[m[4]] for c, m in METROS.items() if m[4]}).loc["2018-06":]
    print("BLS minus EIA, same city (cents): average", (same.mean() * 100).round(1).to_dict(), "\n  average distance", round(flat(same).abs().mean() * 100, 1))
    misses, rows = run(world), []
    for kind, models in misses.items():
        for period in ("choose", "final"):
            t = table_of({n: flat(within(m, period)) for n, m in models.items()}, 2)
            rows.append(t.assign(truth=kind, period=period))
    every = pd.concat(rows).rename_axis("model").reset_index()
    every.to_csv(RESULTS / f"unseen-places-{fuel}.csv", index=False)
    print(every.pivot_table(index="model", columns=["truth", "period"], values=["mean", "p90"]).round(1))
    show = ["A region", "Rest of region", "Tax 1", "Rest + tax 1", "Rest + SEDS 1", "I SEDS 1", "J neighbors 400 mi"]
    for kind, models in misses.items():
        for what, f in (("average miss", lambda x: x.abs().mean()), ("signed", lambda x: x.mean())):
            print(f"\n{kind}, {what} by place since 2018-06, cents")
            print(pd.DataFrame({n: f(models[n].loc["2018-06":]) * 100 for n in show}).round(1))
