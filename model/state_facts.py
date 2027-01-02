"""Writes state-facts.json, which update-prices.mjs reads: each state's gasoline and diesel tax now, and the gallons it uses in a year.

Run it after EIA's tax table changes (February and August) and after prepare_data.py has read the new files.
"""
import json

import pandas as pd

from common import HERE, NOT_IN_DIESEL_TAX, REGION_OF, monthly
from test_final_rules import weights

tax, use = monthly("state-taxes"), weights()
facts = {
    "source": "EIA, Federal and State Motor Fuels Taxes, and State Energy Data System",
    "taxes": tax.index[-1].strftime("%Y-%m"), "gallons": str(use.index[-1]),
    "states": {s: [round(float(tax[s].iloc[-1]), 4), round(float(use[s].iloc[-1] / 0.1203))] for s in sorted(REGION_OF)},
}
diesel, sold = monthly("state-diesel-taxes"), pd.read_csv(HERE / "data" / "diesel-gallons.csv", index_col="year").iloc[-3:]
assert diesel.index[-1] == tax.index[-1]
facts["diesel"] = {
    "gallons": f"{sold.index[0]}-{sold.index[-1]}",
    "states": {s: [round(float(diesel[s].iloc[-1]) + NOT_IN_DIESEL_TAX.get(s, 0), 4), round(float(sold[s].mean() / 1000))] for s in sorted(REGION_OF)},
}
assert all(0 < t < 1.5 and g > 0 for t, g in facts["diesel"]["states"].values())
assert all(0 < t < 1.5 and g > 0 for t, g in facts["states"].values())
(HERE.parent / "state-facts.json").write_text(json.dumps(facts) + "\n")
print(facts["taxes"], len(facts["states"]))
