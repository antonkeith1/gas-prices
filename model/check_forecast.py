"""Is the chosen forecast reliably better than "stays the same"? By year, place, size of change, and with 90% ranges."""
import sys

import numpy as np
import pandas as pd

from common import block_ci, flat, scores, weekly, within

PICK, BASE = "own, US, gap, by place", "stays the same"
if __name__ == "__main__":
    fuel = sys.argv[1] if len(sys.argv) > 1 else "regular"
    misses = pd.read_pickle(f"/tmp/forecast-{fuel}.pkl")
    data = weekly(fuel)
    for h in (1, 2, 4):
        new, old = misses[(h, PICK)], misses[(h, BASE)]
        ok = new.notna() & old.notna()
        new, old = new.where(ok), old.where(ok)
        gain = (old.abs() - new.abs())
        f = within(gain, "final")
        print(f"\n{fuel}, {h} ahead: final {scores(flat(within(old, 'final')))['mean']:.1f} -> {scores(flat(within(new, 'final')))['mean']:.1f} cents, 95% range of the gain {(block_ci(f.mean(axis=1)) * 100).round(1)}, better at {(f.mean() > 0).sum()} of {f.shape[1]} places")
        print("  gain by year", (gain.groupby(gain.index.year).mean().mean(axis=1) * 100).round(1).loc[2016:].to_dict())
        print("  worst places", (f.mean() * 100).round(1).sort_values().head(4).to_dict())
        said, was = (new - old), -old  # both are changes from today
        for size in (0.03, 0.05, 0.10):
            pick = within(said.abs() >= size, "final") & within(ok, "final")
            right = (np.sign(within(said, "final")) == np.sign(within(was, "final"))) & pick
            print(f"  says {size * 100:.0f} cents or more: {pick.sum().sum() / within(ok, 'final').sum().sum() * 100:.0f}% of the time, right direction {right.sum().sum() / pick.sum().sum() * 100:.0f}%")
        # 90% ranges from the misses of the 3 years before, place by place
        half = new.abs().shift(h).rolling(156, min_periods=100).quantile(0.9)
        for p in ("choose", "final"):
            inside = within((new.abs() <= half).where(half.notna() & ok), p)
            print(f"  90% range, {p}: holds {flat(inside).dropna().mean() * 100:.1f}% of the time, half width {flat(within(half, p)).mean() * 100:.0f} cents")
