"""Prices one, two and four weeks ahead, against "the price stays as it is".

Every model is fitted again each January, only on weeks whose outcome was known by then. Data: EIA's own retail prices,
stocks and refinery use. A forecast made in week t knows week t's prices (out Monday evening) and stocks up to t-1.
"""
import sys
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import ElasticNet, LinearRegression, Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

from common import CITIES, HERE, PERIODS, RESULTS, REGION_STATES, WEEKLY_STATES, block_ci, flat, parent_of, scores, table_of, weekly, within

warnings.filterwarnings("ignore")
AHEAD = [1, 2, 4]


def wider(area):
    if area in CITIES or area in WEEKLY_STATES:
        return parent_of(area)
    return "NUS"


def features(data, extra):
    """One row for each week and area. Everything is known on the evening of that week."""
    change, us = data.diff(), data["NUS"].diff()
    parts = []
    for area in data:
        p, d = data[area], change[area]
        up = wider(area)
        gap = p - data[up]
        f = pd.DataFrame({f"d{i}": d.shift(i) for i in range(8)})
        for i in range(4):
            f[f"us{i}"] = us.shift(i)
            f[f"up{i}"] = change[up].shift(i)
        f["rise"] = d.clip(lower=0)
        f["gap"] = gap - gap.rolling(26).mean()      # above or below its usual distance from the wider area
        f["gap4"] = gap - gap.rolling(4).mean()
        f["high"] = p - p.rolling(52).mean()
        turn = 2 * np.pi * data.index.dayofyear / 365.25
        f["sin"], f["cos"] = np.sin(turn), np.cos(turn)
        f["stocks"], f["refineries"] = extra["stocks"], extra["refineries"]
        f["price"] = p
        f["area"] = area
        parts.append(f)
    return pd.concat(parts).set_index("area", append=True).swaplevel()


def fitted(kind, cols, pool, data, table, h, first):
    """Forecast changes from models fitted again each January."""
    y = pd.concat({a: data[a].shift(-h) - data[a] for a in data}).rename_axis(["area", "week"])
    y = y.reindex(table.index)
    out = pd.Series(np.nan, index=table.index)
    weeks = table.index.get_level_values("week")
    ok = table[cols].notna().all(axis=1) & y.notna()
    groups = [data.columns] if pool else [[a] for a in data]
    for year in range(first, data.index[-1].year + 1):
        start = pd.Timestamp(f"{year}-01-01")
        known = ok & (weeks + pd.Timedelta(weeks=h) < start) & (weeks >= "2004-06-01")
        now = (weeks.year == year) & table[cols].notna().all(axis=1)
        for g in groups:
            mine = table.index.get_level_values("area").isin(g)
            a, b = known & mine, now & mine
            if a.sum() < 200 or not b.any():
                continue
            model = {"ols": lambda: LinearRegression(fit_intercept=False), "ridge": lambda: make_pipeline(StandardScaler(), Ridge(alpha=50)),
                     "net": lambda: make_pipeline(StandardScaler(), ElasticNet(alpha=0.0005, l1_ratio=0.5)),
                     "boost": lambda: HistGradientBoostingRegressor(loss="absolute_error", max_iter=150, learning_rate=0.05, max_leaf_nodes=8, min_samples_leaf=200, random_state=1)}[kind]()
            out[b] = model.fit(table.loc[a, cols], y[a]).predict(table.loc[b, cols])
    return out


def run(fuel="regular", first=2016, slow=True):
    data = weekly(fuel).loc["2002":]
    extra = {}
    for n in ("stocks", "refineries"):
        s = pd.read_csv(HERE / "data" / f"other-{n}.csv", index_col="day", parse_dates=True)["value"]
        s = s.diff() / 1000 if n == "stocks" else s - s.rolling(52).mean()
        s.index = s.index + pd.Timedelta(days=10)  # the week that ends Friday is out the Wednesday after: used the Monday after that
        extra[n] = s.reindex(data.index, method="ffill")
    table = features(data, extra)
    d, us, up = [f"d{i}" for i in range(8)], [f"us{i}" for i in range(4)], [f"up{i}" for i in range(4)]
    misses = {}
    for h in AHEAD:
        actual = data.shift(-h) - data
        est = {"stays the same": data * 0, "same change again": data.diff() * h, "half the change again": data.diff() * 0.5,
               "average change of 4 weeks": data.diff().rolling(4).mean() * h, "damped trend": sum(data.diff().ewm(alpha=0.5).mean() * 0.6 ** i for i in range(1, h + 1)),
               "4 week average": data.rolling(4).mean() - data}
        usual = pd.concat([data.diff(h).shift(52 * y - h) for y in range(1, 6)]).groupby(level=0).mean().reindex(data.index)
        est["season, 5 years"] = usual
        plan = {"last change, one share for all": ("ols", ["d0"], True), "last change, share by place": ("ols", ["d0"], False),
                "own 4 changes": ("ols", d[:4], True), "own and US changes": ("ols", d[:4] + us[:2], True),
                "own, US, gap": ("ols", ["d0", "d1", "us0", "us1", "up0", "gap4", "gap"], True),
                "own, US, gap, by place": ("ridge", ["d0", "d1", "us0", "us1", "up0", "gap4", "gap"], False),
                "ridge, all": ("ridge", d + us + up + ["rise", "gap", "gap4", "high", "sin", "cos"], True),
                "ridge, all, stocks": ("ridge", d + us + up + ["rise", "gap", "gap4", "high", "sin", "cos", "stocks", "refineries"], True),
                "elastic net": ("net", d + us + up + ["rise", "gap", "gap4", "high", "sin", "cos", "stocks", "refineries"], True)}
        if slow:
            plan["boosted trees"] = ("boost", d + us + up + ["rise", "gap", "gap4", "high", "sin", "cos", "stocks", "refineries"], True)
        for name, (kind, cols, pool) in plan.items():
            est[name] = fitted(kind, cols, pool, data, table, h, first).unstack("area")[data.columns]
        for name, e in est.items():
            misses[(h, name)] = e.reindex(data.index) - actual
    return data, misses


if __name__ == "__main__":
    pd.set_option("display.width", 200, "display.max_columns", 40, "display.max_rows", 200)
    fuel = sys.argv[1] if len(sys.argv) > 1 else "regular"
    data, misses = run(fuel, slow="quick" not in sys.argv)  # quick leaves out the boosted trees
    if fuel == "regular" or fuel == "midgrade":
        print("The numbers in the project description (stays the same, last 52 weeks):")
        for h in AHEAD:
            m = misses[(h, "stays the same")].dropna(how="all")
            # 52 weekly prices give 52 - h forecasts
            print(h, "ahead: all", round(scores(flat(m.iloc[-(52 - h):]))["mean"], 1), {a: round(m[a].iloc[-(52 - h):].abs().mean() * 100, 1) for a in ("NUS", "SCO", "YDEN")})
    rows = []
    for h in AHEAD:
        same = {n: m for (k, n), m in misses.items() if k == h}
        both = np.logical_and.reduce([m.notna() for m in same.values()])
        for period in ("choose", "final"):
            t = table_of({n: flat(within(m.where(both), period)) for n, m in same.items()}, 2)
            t["gain %"] = ((1 - t["mean"] / t.loc["stays the same", "mean"]) * 100).round(1)
            rows.append(t.assign(ahead=h, period=period))
    every = pd.concat(rows).rename_axis("model").reset_index()
    every.to_csv(RESULTS / f"forecasts-{fuel}.csv", index=False)
    print(every.pivot_table(index="model", columns=["ahead", "period"], values="mean", sort=False).round(1))
    print(every.pivot_table(index="model", columns=["ahead", "period"], values="gain %", sort=False))
    pd.to_pickle(misses, f"/tmp/forecast-{fuel}.pkl")
