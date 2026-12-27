"""The two rules that were picked, exactly as the app would use them each week, against what the app does now.

City rule   a state without its own weekly price but with a city that has one (monthly BLS, or Chicago weekly):
            region now + half of the gap between that city and the region
Tax rule    a state with neither: region now + half of the gap between its fuel taxes and the region's
"""
import numpy as np
import pandas as pd

from common import CITY_STATE, HERE, METROS, REGION_OF, REGION_STATES, RESULTS, WEEKLY_STATES, block_ci, flat, months, monthly, scores, table_of, weekly, within

HALF = 0.5
SPREAD = [s[1:] for s in WEEKLY_STATES if s != "SCA"]  # the West Coast price without California is EIA's own


def weights():
    spent, price = (pd.read_csv(HERE / "data" / f"seds-{x}.csv", index_col="year") for x in ("spent", "price"))
    return spent / price


def tax_gaps(index):
    tax = monthly("state-taxes")
    tax = tax.set_axis(tax.index + pd.DateOffset(months=2)).reindex(index, method="ffill")
    use = weights()
    use = use.set_axis(pd.to_datetime([f"{y + 2}-07-01" for y in use.index])).reindex(index, method="ffill")
    out = {}
    for region, members in REGION_STATES.items():
        m = members.split()
        mean = (tax[m] * use[m]).sum(axis=1) / use[m].sum(axis=1)
        for s in m:
            out[s] = tax[s] - mean
    return pd.DataFrame(out)


def city_gaps(fuel, index):
    """Newest published gap between a state's BLS cities and its region. A month is out by the 15th of the next."""
    by_month, bls = months(weekly(fuel)), monthly(f"monthly-cities-{fuel}")
    out = {}
    for state in REGION_OF:
        gaps = [bls[c] - by_month[REGION_OF[state]].reindex(bls.index) for c, m in METROS.items() if m[1] == state]
        if gaps:
            g = pd.concat(gaps, axis=1).mean(axis=1).dropna()
            out[state] = g.set_axis(g.index + pd.DateOffset(months=1, days=14)).reindex(index, method="ffill", limit=26)
    return pd.DataFrame(out)


def by_place(rule, base):
    return pd.DataFrame({"now": base.abs().mean() * 100, "rule": rule.abs().mean() * 100})


def place_range(gain, runs=5000):
    g = np.asarray(gain)
    rng = np.random.default_rng(1)
    return np.quantile(g[rng.integers(0, len(g), (runs, len(g)))].mean(axis=1), [0.025, 0.975]).round(1)


def coverage(miss, q=0.9):
    """Half width from all the other places, then: how often does it hold at the place left out?"""
    rows = {}
    for p in miss:
        half = np.nanquantile(miss.drop(columns=p).abs().to_numpy(), q)
        rows[p] = (miss[p].dropna().abs() <= half).mean() * 100
    return np.nanquantile(miss.abs().to_numpy(), q) * 100, np.mean(list(rows.values())), rows


if __name__ == "__main__":
    pd.set_option("display.width", 200)
    print("CITY RULE and TAX RULE on 8 states whose own price is hidden, weekly, delays as in real use")
    summary, ranges = [], {}
    for fuel in ("regular", "midgrade", "premium"):
        eia = weekly(fuel).loc["2018-05-21":]
        region = pd.DataFrame({s: eia[REGION_OF[s]] for s in SPREAD})
        actual = pd.DataFrame({s: eia["S" + s] for s in SPREAD})
        tax, city = tax_gaps(eia.index)[SPREAD], city_gaps(fuel, eia.index)
        city["OH"] = (eia["YCLE"] - eia["R20"])  # no BLS city in Ohio: EIA's Cleveland, as Chicago is for Illinois
        est = {"now: region": region, "tax rule": region + HALF * tax, "city rule": region + HALF * city[SPREAD], "city, whole gap": region + city[SPREAD],
               "city half + tax half": region + HALF * tax + HALF * (city[SPREAD] - HALF * tax)}
        miss = {n: e - actual for n, e in est.items()}
        ok = np.logical_and.reduce([m.notna() for m in miss.values()])
        for period in ("choose", "final"):
            t = table_of({n: flat(within(m.where(ok), period)) for n, m in miss.items()})
            summary.append(t.assign(fuel=fuel, period=period))
            print(f"\n{fuel}, {period}\n", t[["n", "mean", "median", "rmse", "signed", "p90", "p95", "max", "in5", "in10", "in15", "in25", "in50"]])
        for rule in ("city rule", "tax rule"):
            t = by_place(within(miss[rule], "final"), within(miss["now: region"], "final"))
            gain = t["now"] - t["rule"]
            weeks = (within(miss["now: region"], "final").abs() - within(miss[rule], "final").abs()).mean(axis=1)
            print(f"{fuel}, {rule}, final, by state:", t.round(1).T.to_dict("list") if False else {s: (round(a, 1), round(b, 1)) for s, a, b in t.itertuples()}, "| gain", round(gain.mean(), 1), "over places", place_range(gain), "over weeks", (block_ci(weeks) * 100).round(1))
        ranges[fuel] = {"city": coverage(miss["city rule"])}

    print("\nTAX RULE, all known places outside Alaska and Hawaii that it could be used for, regular, monthly, final period")
    print("\nTAX RULE on real surveyed state prices of 2008 to 2010 (EIA's dealer survey covered every state until 2010)")
    price, use = pd.read_csv(HERE / "data" / "seds-price.csv", index_col="year") * 0.1203 * 100, weights()
    tax = monthly("state-taxes").loc["2015-01-01"] * 100  # EIA's oldest table: 5 years newer than the prices
    P, W = price.loc[2008:2010].mean(), use.loc[2008:2010].mean()
    gap = lambda v: pd.Series({s: v[s] - sum(v[x] * W[x] for x in m.split()) / sum(W[x] for x in m.split()) for r, m in REGION_STATES.items() for s in m.split()})
    y, x = gap(P), gap(tax)
    keep = [s for s in y.index if s not in ("AK", "HI", "CA") and "S" + s not in WEEKLY_STATES]
    y, x = y[keep], x[keep]
    for share in (0, 0.25, 0.5, 0.75, 1):
        gain = y.abs() - (y - share * x).abs()
        print(f"  share {share}: average miss {(y - share * x).abs().mean():.2f} cents, gain {gain.mean():.2f}, 95% range over {len(keep)} states {place_range(gain)}, better in {(gain > 0).sum()}")

    # ranges for the tax rule: every known place outside Alaska and Hawaii, monthly
    from test_unseen_places import World
    pd.concat(summary).to_csv(RESULTS / "final-rules.csv")
    for fuel in ("regular", "midgrade", "premium"):
        w = World(fuel)
        gaps = tax_gaps(w.eia.index)
        places = {s: (s, w.eia["S" + s]) for s in SPREAD} | {"Chicago": ("IL", w.eia["YORD"])} | {m[0]: (m[1], w.bls[c].reindex(w.eia.index)) for c, m in METROS.items() if m[1] in "PA MI MO DC GA MD AZ".split()}
        m = pd.DataFrame({p: w.eia[REGION_OF[s]] + HALF * gaps[s] - a for p, (s, a) in places.items()}).loc["2018-06":]
        base = pd.DataFrame({p: w.eia[REGION_OF[s]] - a for p, (s, a) in places.items()}).loc["2018-06":]
        for period in ("choose", "final"):
            t = by_place(within(m, period), within(base, period))
            print(f"tax rule, {fuel}, {period}, {len(t)} places: {t['now'].mean():.1f} -> {t['rule'].mean():.1f}, 95% range of the gain {place_range(t['now'] - t['rule'])}, better at {(t['now'] > t['rule']).sum()}")
        ranges[fuel]["tax"] = coverage(m)
    print("\n90% ranges: half width in cents, how often it holds at a place that was left out, by place")
    for fuel, r in ranges.items():
        for rule, (half, holds, each) in r.items():
            print(f"  {fuel} {rule}: {half:.0f}, {holds:.0f}%", {k: round(v) for k, v in each.items()})
