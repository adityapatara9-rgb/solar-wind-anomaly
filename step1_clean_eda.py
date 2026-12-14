"""Step 1-3: load raw OMNI data -> clean -> save processed dataset -> EDA plots.

    python step1_clean_eda.py
"""
import pandas as pd

from src.load_omni import load_omni
from src.preprocess import preprocess
from src import eda

raw = load_omni("data/raw/omni2_hourly.lst")
print(f"{len(raw)} hours: {raw.index.min()} -> {raw.index.max()}, duplicates: {raw.index.duplicated().sum()}")
print("missing % per year:\n", (raw.isna().groupby(raw.index.year).mean() * 100).round(1))

clean, impossible = preprocess(raw)
print("impossible values per column:", impossible)
print("interpolated hours:", int(clean.interpolated.sum()))
clean.to_csv("data/processed/omni_hourly_clean.csv")

for c, (raw_skew, log_skew) in eda.skewness_table(clean).items():
    print(f"skew {c}: raw {raw_skew:.2f}" + (f", log10 {log_skew:.2f}" if log_skew is not None else ""))
print("yearly medians:\n", clean[["V", "B", "Np"]].groupby(clean.index.year).median().round(1))

eda.plot_distributions(clean, "results/figures/eda_distributions.png")
eda.plot_long_series(clean, "results/figures/eda_long_series.png")
eda.plot_event(clean, "2015-03-15", "2015-03-21", "results/figures/event_2015_03_stpatricks.png",
               "St. Patrick's Day storm, 15-21 March 2015",
               marks=[(pd.Timestamp("2015-03-17 05:00"), "shock"), (pd.Timestamp("2015-03-17 22:00"), "Dst min")])
