"""Step 5-6: Isolation Forest vs the statistical detector, both flagging the same number of hours.

Both are built on 2015-2026 and then applied unchanged to 1996-2014, years they have never seen.
This only checks that the methods carry over to other years; the final detectors (step 5) use all years.

    python step4_ml_detection.py
"""
from itertools import combinations

import numpy as np
import pandas as pd

from src.ml_detector import anomaly_scores, features, fit_forests, flag_most_unusual, threshold_for
from src.stat_detector import detect, to_intervals
from src.validate import evaluate, load_icmes, storm_list


def jaccard(a, b):
    return (a & b).sum() / (a | b).sum()


data = pd.read_csv("data/processed/omni_hourly_clean.csv", index_col=0, parse_dates=True)
new = data.loc["2015":]
old = data.loc["1996-06":"2014"]   # the ICME catalogue starts in late May 1996
forests = fit_forests(features(new))

rows, cut = [], None
for period, df in [("2015-2026 (built on)", new), ("1996-2014 (unseen)", old)]:
    stat = detect(df, ref=new).anomaly
    seeds = anomaly_scores(forests, features(df))
    score = seeds.mean(axis=1)
    if cut is None:                                    # set once, on 2015-2026
        cut = threshold_for(score, stat.sum())
        per_seed = [flag_most_unusual(seeds[i], stat.sum()) for i in seeds]
        print("seed stability, mean Jaccard:", round(np.mean([jaccard(a, b) for a, b in combinations(per_seed, 2)]), 3))
    ml = score >= cut
    icmes, storms = load_icmes(df.index), storm_list(df.Dst)
    for name, f in {"statistical": stat, "isolation_forest": ml, "either": stat | ml}.items():
        rows.append({"period": period, "detector": name, "flagged_%": f.mean() * 100,
                     **evaluate(to_intervals(f), icmes, storms), "jaccard_with_stat": jaccard(f, stat)})

table = pd.DataFrame(rows).round(3)
table.to_csv("results/detector_comparison.csv", index=False)
print(table.to_string(index=False))
