"""Data, areas and accuracy numbers shared by the tests."""
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
RESULTS = HERE / "results"

CITY_STATE = {"YBOS": "MA", "YORD": "IL", "YCLE": "OH", "YDEN": "CO", "Y44HO": "TX", "Y05LA": "CA", "YMIA": "FL", "Y35NY": "NY", "Y05SF": "CA", "Y48SE": "WA"}
REGION_STATES = {
    "R1X": "CT ME MA NH RI VT", "R1Y": "DE DC MD NJ NY PA", "R1Z": "FL GA NC SC VA WV",
    "R20": "IL IN IA KS KY MI MN MO NE ND SD OH OK TN WI", "R30": "AL AR LA MS NM TX", "R40": "CO ID MT UT WY",
    "R5XCA": "AK AZ HI NV OR WA", "R50": "CA",
}
# Dollars a gallon that EIA's diesel tax total leaves out and only its note gives: New York's prepaid sales tax, 18, 18 and 17 cents by
# part of the state. Read the notes again with every new table
NOT_IN_DIESEL_TAX = {"NY": 0.175}
STATE_NAMES = dict(zip("Alabama,Alaska,Arizona,Arkansas,California,Colorado,Connecticut,Delaware,District of Columbia,Florida,Georgia,Hawaii,Idaho,Illinois,Indiana,Iowa,Kansas,Kentucky,Louisiana,Maine,Maryland,Massachusetts,Michigan,Minnesota,Mississippi,Missouri,Montana,Nebraska,Nevada,New Hampshire,New Jersey,New Mexico,New York,North Carolina,North Dakota,Ohio,Oklahoma,Oregon,Pennsylvania,Rhode Island,South Carolina,South Dakota,Tennessee,Texas,Utah,Vermont,Virginia,Washington,West Virginia,Wisconsin,Wyoming".split(","),
                       "AL,AK,AZ,AR,CA,CO,CT,DE,DC,FL,GA,HI,ID,IL,IN,IA,KS,KY,LA,ME,MD,MA,MI,MN,MS,MO,MT,NE,NV,NH,NJ,NM,NY,NC,ND,OH,OK,OR,PA,RI,SC,SD,TN,TX,UT,VT,VA,WA,WV,WI,WY".split(",")))
REGION_OF = {s: r for r, states in REGION_STATES.items() for s in states.split()}
CITIES = list(CITY_STATE)
# The 23 metro areas with monthly prices from BLS: [name, state, latitude, longitude, the same city at EIA]
METROS = {
    "S11A": ["Boston", "MA", 42.36, -71.06, "YBOS"], "S12A": ["New York", "NY", 40.71, -74.01, "Y35NY"],
    "S12B": ["Philadelphia", "PA", 39.95, -75.17, None], "S23A": ["Chicago", "IL", 41.88, -87.63, "YORD"],
    "S23B": ["Detroit", "MI", 42.33, -83.05, None], "S24A": ["Minneapolis", "MN", 44.98, -93.27, None],
    "S24B": ["St. Louis", "MO", 38.63, -90.2, None], "S35A": ["Washington", "DC", 38.91, -77.04, None],
    "S35B": ["Miami", "FL", 25.76, -80.19, "YMIA"], "S35C": ["Atlanta", "GA", 33.75, -84.39, None],
    "S35D": ["Tampa", "FL", 27.95, -82.46, None], "S35E": ["Baltimore", "MD", 39.29, -76.61, None],
    "S37A": ["Dallas", "TX", 32.78, -96.8, None], "S37B": ["Houston", "TX", 29.76, -95.37, "Y44HO"],
    "S48A": ["Phoenix", "AZ", 33.45, -112.07, None], "S48B": ["Denver", "CO", 39.74, -104.99, "YDEN"],
    "S49A": ["Los Angeles", "CA", 34.05, -118.24, "Y05LA"], "S49B": ["San Francisco", "CA", 37.77, -122.42, "Y05SF"],
    "S49C": ["Riverside", "CA", 33.95, -117.4, None], "S49D": ["Seattle", "WA", 47.61, -122.33, "Y48SE"],
    "S49E": ["San Diego", "CA", 32.72, -117.16, None], "S49F": ["Honolulu", "HI", 21.31, -157.86, None],
    "S49G": ["Anchorage", "AK", 61.22, -149.9, None],
}
WEEKLY_STATES = ["SCA", "SCO", "SFL", "SMA", "SMN", "SNY", "SOH", "STX", "SWA"]


def parent_of(area):
    """What the app falls back to when this area has no price: the state, or else the region."""
    if area in CITY_STATE:
        state = "S" + CITY_STATE[area]
        return state if state in WEEKLY_STATES else REGION_OF[CITY_STATE[area]]
    return REGION_OF[area[1:]]


# Chosen before any score was looked at. EIA changed how it surveys in May 2018, so nothing earlier is used to choose
PERIODS = {"older": ("2003-06-01", "2018-05-20"), "choose": ("2018-05-21", "2023-12-31"), "final": ("2024-01-01", "2026-12-31")}


def weekly(name="regular"):
    table = pd.read_csv(HERE / "data" / f"weekly-{name}.csv", index_col="week", parse_dates=True)
    return table.asfreq("7D")


def months(table):
    """Weekly prices averaged by calendar month."""
    out = table.groupby(table.index.strftime("%Y-%m")).mean()
    out.index = pd.to_datetime(out.index)
    return out


def monthly(name):
    """A CSV with one row a month."""
    return pd.read_csv(HERE / "data" / f"{name}.csv", index_col="month", parse_dates=True)


def within(table, period):
    return table.loc[slice(*PERIODS[period])]


def scores(miss):
    """miss: estimate minus actual, in dollars. Everything comes back in cents or percent."""
    m = pd.Series(np.asarray(miss, dtype=float)).dropna() * 100
    a = m.abs()
    if not len(m):
        return {"n": 0}
    out = {"n": len(m), "mean": a.mean(), "median": a.median(), "rmse": (m ** 2).mean() ** 0.5, "signed": m.mean(), "p90": a.quantile(0.9), "p95": a.quantile(0.95), "max": a.max()}
    out |= {f"in{c}": (a <= c).mean() * 100 for c in (5, 10, 15, 25, 50)}
    return out


def table_of(misses, digits=1):
    return pd.DataFrame({k: scores(v) for k, v in misses.items()}).T.round(digits)


def flat(miss):
    return miss.stack(future_stack=True) if isinstance(miss, pd.DataFrame) else miss


def block_ci(diff_by_week, block=13, runs=2000, seed=1):
    """95% range of the average of a weekly series, drawing 13-week blocks because weeks are not independent."""
    x = diff_by_week.dropna().to_numpy()
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, len(x), (runs, int(np.ceil(len(x) / block))))
    means = np.array([np.concatenate([np.take(x, np.arange(s, s + block), mode="wrap") for s in row])[: len(x)].mean() for row in starts])
    return np.quantile(means, [0.025, 0.975])
