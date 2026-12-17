"""Step 7a: score every statistical configuration against the ICME catalogue and the Dst storm list.

    python step3_validate.py
"""
import pandas as pd

from src.validate import evaluate, load_icmes, storm_list

df = pd.read_csv("data/processed/omni_hourly_clean.csv", index_col=0, parse_dates=True)
icmes, storms = load_icmes(df.index), storm_list(df.Dst)
storms.to_csv("results/storms_dst_below_50.csv", index=False)
print(f"{len(icmes)} catalogue ICMEs, {len(storms)} storms (Dst < -50), {(storms.dst_min < -100).sum()} intense (< -100)")

rows = []
summary = pd.read_csv("results/stat_summary.csv")   # only the configs of the latest step 2 run, not leftover files
for config in sorted(summary.config + "_k" + summary.k.astype(str)):
    det = pd.read_csv(f"results/stat_intervals/{config}.csv", parse_dates=["start", "end"])
    rows.append({"config": config, **evaluate(det, icmes, storms, df.index)})
table = pd.DataFrame(rows).round(3)
table.to_csv("results/stat_validation.csv", index=False)
print(table.to_string(index=False))
