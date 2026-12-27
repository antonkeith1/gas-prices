"""Writes state-facts.json, which update-prices.mjs reads: each state's gasoline tax now, and the gallons it uses in a year.

Run it after EIA's tax table changes (February and August) and after prepare_data.py has read the new files.
"""
import json

from common import HERE, REGION_OF, monthly
from test_final_rules import weights

tax, use = monthly("state-taxes"), weights()
facts = {
    "source": "EIA, Federal and State Motor Fuels Taxes, and State Energy Data System",
    "taxes": tax.index[-1].strftime("%Y-%m"), "gallons": str(use.index[-1]),
    "states": {s: [round(float(tax[s].iloc[-1]), 4), round(float(use[s].iloc[-1] / 0.1203))] for s in sorted(REGION_OF)},
}
assert all(0 < t < 1.5 and g > 0 for t, g in facts["states"].values())
(HERE.parent / "state-facts.json").write_text(json.dumps(facts) + "\n")
print(facts["taxes"], len(facts["states"]))
