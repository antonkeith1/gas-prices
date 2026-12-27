"""Places that had their own weekly price until some weeks ago: which correction of the wider area is best?

Models A to G. The wider area's price is this week's. The place's own prices stop `late` weeks earlier.
"""
import numpy as np
import pandas as pd

from common import CITIES, PERIODS, RESULTS, WEEKLY_STATES, block_ci, flat, parent_of, scores, table_of, weekly, within

WINDOWS = [1, 2, 4, 8, 13, 26, 52, 104]
LATE = [1, 2, 4, 8, 13, 26, 52]


def models(local, parent, late):
    """Every estimate of `local`, using its prices only up to `late` weeks ago."""
    gap, ratio = local - parent, local / parent
    out = {"A wider area as it is": parent, "last price seen": local.shift(late)}
    for w in WINDOWS:
        out[f"D gap, {w} weeks"] = parent + gap.shift(late).rolling(w, min_periods=w).mean()
        out[f"E ratio, {w} weeks"] = parent * ratio.shift(late).rolling(w, min_periods=w).mean()
    for half in (1, 2, 4, 8, 26):
        out[f"F weighted gap, half life {half}"] = parent + gap.shift(late).ewm(halflife=half, min_periods=8).mean()
    # B and C: one average over everything known up to then
    out["B gap, all history"] = parent + gap.shift(late).expanding(104).mean()
    out["C ratio, all history"] = parent * ratio.shift(late).expanding(104).mean()
    # G: the 4 week gap, moved by how the gap usually changes between these two times of year (last 3 years)
    smooth = gap.rolling(5, center=True, min_periods=1).mean()
    usual = sum(smooth.shift(52 * y) - smooth.shift(52 * y + late) for y in (1, 2, 3)) / 3
    base = out["D gap, 4 weeks"]
    out["G 4 week gap with season"] = base + (usual if late > 2 else usual.shift(0))
    return out


def run(fuel="regular"):
    data = weekly(fuel)
    areas = [a for a in CITIES + WEEKLY_STATES if a in data]
    misses = {}
    for late in LATE:
        for area in areas:
            local = data[area]
            for name, est in models(local, data[parent_of(area)], late).items():
                misses.setdefault((late, name), {})[area] = est - local
    return {k: pd.DataFrame(v) for k, v in misses.items()}


def shared(misses, late, period):
    """The same weeks and places for every model."""
    these = {n: within(m, period) for (l, n), m in misses.items() if l == late}
    both = np.logical_and.reduce([m.notna() for m in these.values()])
    return {n: m.where(both) for n, m in these.items()}


if __name__ == "__main__":
    misses = run()
    rows = []
    for late in LATE:
        for period in PERIODS:
            t = table_of({n: flat(m) for n, m in shared(misses, late, period).items()}, 2)
            rows.append(t.assign(late=late, period=period))
    every = pd.concat(rows).rename_axis("model").reset_index()
    every.to_csv(RESULTS / "known-places-regular.csv", index=False)
    pd.set_option("display.width", 250, "display.max_columns", 30, "display.max_rows", 200)
    print(every.pivot_table(index="model", columns=["late", "period"], values="mean").loc[:, pd.IndexSlice[:, ["choose", "final"]]].round(1))
    best = shared(misses, 1, "final")
    print("\nOne week late, final period\n", every[(every.late == 1) & (every.period == "final")].set_index("model").drop(columns=["late", "period"]).loc[["A wider area as it is", "last price seen", "D gap, 1 weeks", "D gap, 4 weeks", "E ratio, 4 weeks"]])
    print("\nBy place, final period, one week late (cents)")
    print(pd.DataFrame({n: best[n].abs().mean() * 100 for n in ["A wider area as it is", "last price seen", "D gap, 1 weeks", "D gap, 4 weeks", "D gap, 52 weeks"]}).round(1))
    print("\nReported earlier: 11.67 as it is, 3.63 four week gap, 3.65 four week ratio, 6.36 fixed ratio. All years here:")
    for n in ["A wider area as it is", "D gap, 4 weeks", "E ratio, 4 weeks", "C ratio, all history"]:
        m = misses[(1, n)]
        print(f"  {n}: since 2003-06 {scores(flat(m.loc['2003-06-01':]))['mean']:.2f}, since 2018-05 {scores(flat(m.loc['2018-05-21':]))['mean']:.2f}, last 104 weeks {scores(flat(m.iloc[-104:]))['mean']:.2f}, last 52 {scores(flat(m.iloc[-52:]))['mean']:.2f}")
    a, d = best["A wider area as it is"].abs().mean(axis=1), best["D gap, 4 weeks"].abs().mean(axis=1)
    print("Gain of the 4 week gap, 95% range in cents:", (block_ci(a - d) * 100).round(1))
