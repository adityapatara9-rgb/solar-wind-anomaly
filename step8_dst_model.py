"""Step 8: why do some anomalies cause storms? Physics model of Dst driven only by the solar wind.

    python step8_dst_model.py
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.dst_model import E_MIN, electric_field, predict_dst
from src.eda import BLUE, INK, style
from src.geomagnetic import add_min_dst
from src.validate import f1_csi, skill

df = pd.read_csv("data/processed/omni_hourly_clean.csv", index_col=0, parse_dates=True)
cat = pd.read_csv("results/anomaly_catalogue.csv", parse_dates=["start", "end"])
model, e = predict_dst(df), electric_field(df)

both = pd.DataFrame({"model": model, "observed": df.Dst}).dropna()
print(f"all {len(both)} hours: correlation {both.model.corr(both.observed):.3f}, RMSE {np.sqrt(((both.model - both.observed) ** 2).mean()):.1f} nT, mean absolute error {(both.model - both.observed).abs().mean():.1f} nT")

# same time window as the observed minimum
cat["model_min_dst"] = add_min_dst(cat, model).min_dst
cat["hours_of_supply"] = [(e[s:t] > E_MIN).sum() for s, t in zip(cat.start, cat.end)]
cat["max_E"] = [e[s:t].max() for s, t in zip(cat.start, cat.end)]
cat = cat.dropna(subset=["model_min_dst"])
storm, predicted = cat.min_dst < -50, cat.model_min_dst < -50
print(f"{len(cat)} intervals: correlation {cat.model_min_dst.corr(cat.min_dst):.3f}, "
      f"storms predicted {predicted[storm].mean():.1%}, storm predictions that were right {storm[predicted].mean():.1%}")
hit, false_alarm, miss, quiet = (storm & predicted).sum(), (~storm & predicted).sum(), (storm & ~predicted).sum(), (~storm & ~predicted).sum()
f1, csi = f1_csi(storm[predicted].mean(), predicted[storm].mean())
print(f"{hit} hits, {false_alarm} false alarms, {miss} missed, {quiet} quiet: F1 {f1:.2f}, CSI {csi:.2f}, TSS {skill(hit, false_alarm, miss, quiet)[0]:.2f}")
intense = cat[cat.min_dst < -100]
print(f"{len(intense)} intense: median observed {intense.min_dst.median():.0f}, median model {intense.model_min_dst.median():.0f}")

why = (cat.assign(had_storm=storm, storm_predicted=predicted)[cat.type.isin(["ICME", "SIR", "HSS"])]
       .groupby(["type", "had_storm"]).agg(intervals=("type", "size"), max_V=("max_V", "median"), max_B=("max_B", "median"), min_Bz=("min_Bz", "median"),
                                           max_E=("max_E", "median"), hours_of_supply=("hours_of_supply", "median"), storm_predicted=("storm_predicted", "mean")).round(2))
why.to_csv("results/why_storms.csv")
print(why.to_string())

cases = {"March 2015": ("2015-03-16", "2015-03-21"), "September 2017, ICMEs": ("2017-09-06", "2017-09-11"),
         "September 2017, SIR": ("2017-09-26", "2017-09-30"), "May 2024": ("2024-05-10", "2024-05-15")}
fig, axes = plt.subplots(2, 2, figsize=(14, 7))
for ax, (title, (a, b)) in zip(axes.flat, cases.items()):
    ax.plot(df.Dst[a:b], color=INK, lw=1.6, label="observed Dst")
    ax.plot(model[a:b], color=BLUE, lw=1.6, label="model, solar wind only")
    ax.set_title(f"{title}: observed {df.Dst[a:b].min():.0f}, model {model[a:b].min():.0f} nT", fontsize=10)
    ax.set_ylabel("Dst (nT)", fontsize=9)
    style(ax)
    ax.tick_params(axis="x", rotation=20)
axes[0, 0].legend(fontsize=9, frameon=False)
fig.tight_layout()
fig.savefig("results/figures/dst_model_cases.png", dpi=150)
