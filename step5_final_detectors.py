"""Step 5-7: final detectors built on all years (1996-2026), threshold choice, link with Dst.

Neither detector ever sees Dst, so Dst is an independent check.

    python step5_final_detectors.py
"""
import pandas as pd

from src.geomagnetic import add_min_dst, compare_with_chance
from src.ml_detector import anomaly_scores, features, fit_forests, flag_most_unusual
from src.stat_detector import K, detect, to_intervals
from src.validate import daily_skill, evaluate, load_icmes, storm_list

df = pd.read_csv("data/processed/omni_hourly_clean.csv", index_col=0, parse_dates=True)
icmes, storms = load_icmes(df.index), storm_list(df.Dst)
x = features(df)
forest = anomaly_scores(fit_forests(x), x).mean(axis=1)


def row(name, k, f):
    iv = to_intervals(f)
    return {"detector": name, "k": k, "flagged_%": f.mean() * 100, **evaluate(iv, icmes, storms, df.index), **daily_skill(iv, df.Dst),
            **compare_with_chance(add_min_dst(iv, df.Dst), df.Dst)}


sensitivity = []
for k in (2.0, 2.5, 3.0, 3.5, 4.0):
    stat = detect(df, k).anomaly
    ml = flag_most_unusual(forest, stat.sum())          # always the same number of hours as the statistical detector
    sensitivity += [row("statistical", k, stat), row("isolation_forest", k, ml), row("either", k, stat | ml), row("both", k, stat & ml)]
    if k == K:
        pd.DataFrame({"statistical": stat, "isolation_forest": ml})[stat | ml].to_csv("results/flagged_hours.csv")
sensitivity = pd.DataFrame(sensitivity).round(3)
sensitivity.to_csv("results/threshold_sensitivity.csv", index=False)
print(sensitivity.to_string(index=False))

# southward Bz is what drives storms, so check that the link with Dst survives without it
res = detect(df)
stat = (res.filter(like="z_").drop(columns="z_Bz").abs() > K).any(axis=1) | res.jump_flag
x = x.drop(columns=["Bz", "Bz_std_6h"])
ml = flag_most_unusual(anomaly_scores(fit_forests(x), x).mean(axis=1), res.anomaly.sum())
no_bz = pd.DataFrame([row("statistical", K, stat), row("isolation_forest", K, ml), row("either", K, stat | ml)]).round(3)
no_bz.to_csv("results/dst_link_without_bz.csv", index=False)
print("\nwithout Bz:\n" + no_bz.to_string(index=False))
