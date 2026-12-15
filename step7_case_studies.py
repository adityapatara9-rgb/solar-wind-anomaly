"""Case studies: four events with the catalogue intervals shaded by type.

    python step7_case_studies.py
"""
import pandas as pd

from src.eda import plot_event

CASES = {  # file name: (start, end, title)
    "case_2015_03_icme": ("2015-03-15", "2015-03-20", "March 2015: ICME with shock, Dst -234 nT"),
    "case_2017_09_icme": ("2017-09-06", "2017-09-11", "September 2017: two ICMEs in a row, only the second brings a storm"),
    "case_2017_09_sir": ("2017-09-25", "2017-09-30", "27 September 2017: stream interaction region and fast stream, no ICME"),
    "case_2024_05_icme": ("2024-05-09", "2024-05-15", "May 2024: merged ICMEs, Dst -406 nT"),
}

df = pd.read_csv("data/processed/omni_hourly_clean.csv", index_col=0, parse_dates=True)
cat = pd.read_csv("results/anomaly_catalogue.csv", parse_dates=["start", "end"])
shocks = pd.read_csv("results/shock_like_events.csv", parse_dates=["start"]).start
for name, (start, end, title) in CASES.items():
    w = df.loc[start:end]
    rows = cat[(cat.start <= w.index[-1]) & (cat.end >= w.index[0])]
    clipped = rows.assign(start=rows.start.clip(lower=w.index[0]), end=rows.end.clip(upper=w.index[-1]))
    marks = [(t, "shock") for t in shocks[shocks.between(w.index[0], w.index[-1])]] + [(w.Dst.idxmin(), "Dst min\n")]
    plot_event(df, start, end, f"results/figures/{name}.png", title, marks, clipped)
    print(f"\n{title}\n" + rows.drop(columns=["max_Tp", "max_Pdyn"]).to_string(index=False))
