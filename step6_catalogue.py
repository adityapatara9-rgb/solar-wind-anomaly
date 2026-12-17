"""Step 5-7: catalogue of anomalous intervals: properties, type (ICME / SIR / HSS), storm effect.

    python step6_catalogue.py
"""
import numpy as np
import pandas as pd

from src.classify import classify, hourly_physics
from src.eda import plot_types
from src.geomagnetic import add_min_dst, compare_with_chance
from src.stat_detector import to_intervals
from src.validate import load_hss, load_icmes, overlaps, storm_list

df = pd.read_csv("data/processed/omni_hourly_clean.csv", index_col=0, parse_dates=True)
flags = pd.read_csv("results/flagged_hours.csv", index_col=0, parse_dates=True).reindex(df.index, fill_value=False)
icmes = load_icmes(df.index)
phys = hourly_physics(df)

cat = classify(to_intervals(flags.any(axis=1)), df, icmes)
hours = [slice(s, e) for s, e in zip(cat.start, cat.end)]
cat["confidence"] = ["high" if flags[h].all(axis=1).any() else "candidate" for h in hours]   # high = both detectors agree on some hour
cat["detected_by"] = ["both" if flags[h].any().all() else flags[h].any().idxmax() for h in hours]
for c in ["V", "Np", "Tp", "B", "Pdyn"]:
    cat[f"max_{c}"] = [df[c][h].max() for h in hours]
cat["min_Bz"] = [df.Bz[h].min() for h in hours]
cat["median_T_ratio"] = [phys.t_ratio[h].median() for h in hours]
cat = add_min_dst(cat, df.Dst)
cat["storm"] = np.select([cat.min_dst < -100, cat.min_dst < -50], ["intense", "moderate"], "none")
cat.drop(columns="dst_window_h").to_csv("results/anomaly_catalogue.csv", index=False, float_format="%.2f")
print(f"{len(cat)} intervals, confidence: {cat.confidence.value_counts().to_dict()}")

by_type = pd.DataFrame([{"type": t, "intervals": len(g), "median_hours": g.duration_h.median(), "with_shock": g.shock.mean(),
                         "median_min_dst": g.min_dst.median(), **compare_with_chance(g, df.Dst),
                         "share_with_intense_storm": (g.min_dst < -100).mean()} for t, g in cat.groupby("type")]).round(3)
by_type.to_csv("results/storms_by_type.csv", index=False)
print(by_type.to_string(index=False))

# how good are the rules? hide the ICME catalogue from them and compare with events of known type
hss = load_hss()
is_icme, is_hss = overlaps(cat, icmes).any(axis=1), overlaps(cat, hss).any(axis=1)
known = pd.Series(np.select([is_icme & ~is_hss, is_hss & ~is_icme], ["known ICME", "known HSS/SIR"], ""), name="truth")
rules = pd.crosstab(known[known != ""], classify(cat[["start", "end"]], df).type, normalize="index").round(3)
rules.to_csv("results/classification_check.csv")
print("\nrules without the catalogue vs known events:\n" + rules.to_string())

# events that match neither an ICME nor a storm: what are they? The first reason that fits counts
storms = storm_list(df.Dst)
on_storm = overlaps(cat, storms.assign(start=storms.start - pd.Timedelta("12h"))).any(axis=1)
rest = cat[~is_icme & ~on_storm]
reason = np.select([rest.type.isin(["SIR", "HSS"]), rest.max_B < 4, rest.min_dst <= -30, rest.type == "ICME candidate"],
                   ["fast stream or SIR", "unusually weak field (max |B| < 4 nT)", "weak disturbance at Earth (Dst -30 to -50 nT)", "ICME candidate"], "no explanation")
unmatched = pd.Series(reason).value_counts().rename_axis("reason").reset_index(name="events")
unmatched["share"] = (unmatched.events / len(rest)).round(3)
unmatched.to_csv("results/unmatched_events.csv", index=False)
print(f"\n{len(rest)} of {len(cat)} events match neither an ICME nor a storm:\n" + unmatched.to_string(index=False))

shocks = to_intervals(phys.shock_like, min_len=1).drop(columns="duration_h")
shocks["near_icme_arrival"] = overlaps(shocks, icmes.assign(start=icmes.start - pd.Timedelta("3h"), end=icmes.start + pd.Timedelta("3h"))).any(axis=1)
shocks["in_catalogue"] = overlaps(shocks, cat).any(axis=1)
shocks.to_csv("results/shock_like_events.csv", index=False)
print(f"\n{len(shocks)} shock-like events, {shocks.near_icme_arrival.sum()} at an ICME arrival, {shocks.in_catalogue.sum()} inside a catalogue interval")

plot_types(cat, "results/figures/types_violin.png")
