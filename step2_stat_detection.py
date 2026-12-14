"""Step 4: statistical detector for every baseline x threshold, saves one interval list per combination.

    python step2_stat_detection.py
"""
import pandas as pd

from src.stat_detector import detect, to_intervals
from src.eda import plot_yearly_rate

df = pd.read_csv("data/processed/omni_hourly_clean.csv", index_col=0, parse_dates=True)
CONFIGS = {  # name: (detect kwargs, thresholds)
    "global": (dict(window=None), [3.0, 3.5, 4.0]),
    "rolling_centered": (dict(window="27D", center=True), [3.0, 3.5, 4.0]),
    "rolling_trailing": (dict(window="27D", center=False), [3.0, 3.5, 4.0]),
    "iqr": (dict(method="iqr"), [1.5, 2.0, 3.0]),   # Tukey fences, global
}

summary, yearly = [], {}
for name, (kwargs, thresholds) in CONFIGS.items():
    for k in thresholds:
        res = detect(df, k, **kwargs)
        iv = to_intervals(res.anomaly)
        iv.to_csv(f"results/stat_intervals/{name}_k{k}.csv", index=False)
        summary.append({"config": name, "k": k, "flagged_%": round(res.anomaly.mean() * 100, 2),
                        "shock_hours": int(res.jump_flag.sum()), "intervals": len(iv),
                        "median_duration_h": iv.duration_h.median()})
        if k == 3.5:
            yearly[name] = res.anomaly.groupby(df.index.year).mean() * 100

summary = pd.DataFrame(summary)
summary.to_csv("results/stat_summary.csv", index=False)
print(summary.to_string(index=False))

rates = pd.DataFrame({"global baseline": yearly["global"], "27-day rolling (centered)": yearly["rolling_centered"]})
print(rates.round(1).T.to_string())
plot_yearly_rate(rates, "results/figures/stat_yearly_rate.png", "Flagged hours per year, k = 3.5 (2026 = only 10 days)")
