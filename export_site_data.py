"""Turn the saved project results into small JSON files for the website.

The flags always come from the saved results. The detectors are run again only to read their inner values
(z, tree depth, score), and the script stops if they do not reproduce the saved flags exactly.

    python export_site_data.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn

from sklearn.ensemble import IsolationForest

from src.classify import hourly_physics
from src.dst_model import E_MIN, electric_field, predict_dst
from src.ml_detector import anomaly_scores, features, fit_forests, threshold_for
from src.stat_detector import JUMP_PARAMS, K, MAD_TO_SIGMA, detect, log_params
from src.validate import load_icmes, overlaps

OUT = Path("site/data")
SERIES = {"V": 0, "Np": 1, "Tp": 0, "B": 1, "Bz": 1, "Dst": 0}      # column: decimals kept
HOUR = pd.Timedelta("1h")

df = pd.read_csv("data/processed/omni_hourly_clean.csv", index_col=0, parse_dates=True)
flags = pd.read_csv("results/flagged_hours.csv", index_col=0, parse_dates=True).reindex(df.index, fill_value=False)
cat = pd.read_csv("results/anomaly_catalogue.csv", parse_dates=["start", "end"], keep_default_na=False, na_values=[""])
shocks = pd.read_csv("results/shock_like_events.csv", parse_dates=["start", "end"])
icmes = load_icmes(df.index)
code = flags.statistical.astype(int) + 2 * flags.isolation_forest.astype(int)      # 0 none, 1 statistical, 2 ML, 3 both


def numbers(s, digits=1):
    return [None if pd.isna(x) else int(x) if digits == 0 else round(float(x), digits) for x in s.round(digits)]


def stamp(t):
    return None if t is None or pd.isna(t) else pd.Timestamp(t).strftime("%Y-%m-%dT%H:%MZ")


def save(name, data):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, separators=(",", ":"), allow_nan=False, default=float), encoding="utf-8")
    print(f"{name:26s} {path.stat().st_size / 1024:8.0f} KB")


def block(w):
    return {"t0": stamp(w.index[0]), **{c: numbers(w[c], d) for c, d in SERIES.items()}, "flag": "".join(code[w.index].astype(str))}


# ---- 30 years, one value per day
day = df.resample("1D").agg({"V": "mean", "Np": "mean", "Tp": "mean", "B": "mean", "Bz": "min", "Dst": "min"})
day_flag = flags.resample("1D").max().astype(bool)
save("overview_daily.json", {"t0": stamp(day.index[0]), **{c: numbers(day[c], d) for c, d in SERIES.items()},
                             "flag": "".join((day_flag.statistical.astype(int) + 2 * day_flag.isolation_forest.astype(int)).astype(str))})

# ---- every hour, one file per year, loaded only when the visitor looks at that year
for year, w in df.groupby(df.index.year):
    save(f"hourly/{year}.json", block(w))

# ---- catalogue
cols = ["start", "end", "duration_h", "type", "detected_by", "shock", "max_V", "max_Np", "max_Tp", "max_B", "min_Bz", "max_Pdyn", "min_dst", "storm"]
rows = cat[cols].copy()
rows["start"], rows["end"] = rows.start.map(stamp), rows.end.map(stamp)
save("catalogue.json", {"columns": cols, "rows": json.loads(rows.to_json(orient="values", double_precision=2))})

# ---- featured events
EVENTS = {"2015-03": ("St. Patrick's Day storm", "2015-03-17 12:00"), "2017-09": ("September 2017, a double hit", "2017-09-08 10:00"), "2024-05": ("The May 2024 superstorm", "2024-05-11")}
e_field, model = electric_field(df), predict_dst(df)
for name, (title, inside) in EVENTS.items():
    t = pd.Timestamp(inside)
    iv = cat[(cat.start <= t) & (cat.end >= t)].iloc[0]
    w = df[iv.start - 3 * pd.Timedelta("1D"):iv.end + 3 * pd.Timedelta("1D")]
    inner = df[iv.start:iv.end]
    icme = icmes[(icmes.start <= iv.end) & (icmes.end >= iv.start)].sort_values("dst").iloc[0]      # the ICME behind the deepest Dst
    shock = shocks[(shocks.end >= icme.start - 3 * HOUR) & (shocks.start <= icme.start + 3 * HOUR)].iloc[0]
    near = cat[(cat.start <= w.index[-1]) & (cat.end >= w.index[0])]
    save(f"events/{name}.json", {
        "id": name, "title": title, "start": stamp(iv.start), "end": stamp(iv.end), "type": iv.type, **block(w), "model": numbers(model[w.index], 0),
        "intervals": [{"start": stamp(r.start), "end": stamp(r.end), "type": r.type} for r in near.itertuples()],
        "magnetic_cloud": int(icme.magnetic_cloud),      # catalogue code: 2 = magnetic cloud, 1 = some of its features, 0 = not one
        "notes": {"shock": stamp(shock.start), "sheath": stamp(icme.start), "cloud": stamp(icme.icme_start), "icme_end": stamp(icme.end),
                  "bz_min": stamp(inner.Bz.idxmin()), "dst_min": stamp(inner.Dst.idxmin())},
        "values": {"V": inner.V.max(), "B": inner.B.max(), "Bz": inner.Bz.min(), "Dst": inner.Dst.min(), "Np": inner.Np.max(),
                   "energy_hours": int((e_field[iv.start:iv.end] > E_MIN).sum()), "model_dst": round(model[iv.start:iv.end].min())}})

# ---- headline numbers
sens = pd.read_csv("results/threshold_sensitivity.csv")
final = sens[(sens.detector == "either") & (sens.k == K)].iloc[0]
why = pd.read_csv("results/why_storms.csv").set_index(["type", "had_storm"])
by_type = pd.read_csv("results/storms_by_type.csv").set_index("type")
donki = pd.read_csv("results/donki_shock_strength.csv").set_index("speed_jump")
valid = pd.read_csv("results/stat_validation.csv").set_index("config")
both = flags.all(axis=1)
ok = model.notna()
save("metrics.json", {
    "hours": len(df), "years": df.index[-1].year - df.index[0].year, "first_year": df.index[0].year, "last_year": df.index[-1].year, "k": K,
    "intervals": len(cat), "flagged": final["flagged_%"] / 100, "icme_recall": final.icme_recall, "icme_chance": final.icme_recall_by_chance,
    "storm_recall": final.storm_recall, "intense_recall": final.intense_storm_recall, "intense_storms": int((pd.read_csv("results/storms_dst_below_50.csv").dst_min < -100).sum()),
    "storms": len(pd.read_csv("results/storms_dst_below_50.csv")), "icmes": len(icmes),
    "share_with_storm": final.share_with_storm, "share_by_chance": final.share_by_chance, "lift": final.lift,
    "hours_both": both.mean(), "hours_only_stat": (flags.statistical & ~both).mean(), "hours_only_ml": (flags.isolation_forest & ~both).mean(),
    "n_both": int(both.sum()), "n_only_stat": int((flags.statistical & ~both).sum()), "n_only_ml": int((flags.isolation_forest & ~both).sum()),
    "jaccard": both.sum() / flags.any(axis=1).sum(),
    "supply_storm": why.loc[("ICME", True), "hours_of_supply"], "supply_calm": why.loc[("ICME", False), "hours_of_supply"],
    "e_min": E_MIN, "v_median": df.V.median(), "bz_at_v_median": -E_MIN * 1e3 / df.V.median(),      # E = V x southward Bz
    "v_storm": why.loc[("ICME", True), "max_V"], "v_calm": why.loc[("ICME", False), "max_V"],
    "n_icme_storm": int(why.loc[("ICME", True), "intervals"]), "n_icme_calm": int(why.loc[("ICME", False), "intervals"]),
    "model_corr": model[ok].corr(df.Dst[ok]), "donki_strong": donki.loc["> 100", "found_as_shock"], "donki_weak": donki.loc["< 25 km/s", "found_as_shock"],
    "global_icme": valid.loc["global_k3.0", "icme_recall"], "rolling_icme": valid.loc["rolling_centered_k3.0", "icme_recall"],
    "global_intense35": valid.loc["global_k3.5", "intense_storm_recall"], "rolling_intense35": valid.loc["rolling_centered_k3.5", "intense_storm_recall"],
    "types": {t: {"n": int(r.intervals), "storm": r.share_with_storm, "chance": r.share_by_chance, "intense": r.share_with_intense_storm} for t, r in by_type.iterrows()},
})

# ---- baselines for the live panel, which runs the statistical detector and the Dst model in the browser
def center_sigma(x):
    return [float(x.median()), float(MAD_TO_SIGMA * (x - x.median()).abs().median())]


logs = log_params(df)
save("live.json", {"k": K, "e_min": E_MIN, "rmse": float(((model - df.Dst) ** 2).mean() ** 0.5),
                   "level": {c: center_sigma(logs[c]) for c in logs}, "jump": {c: center_sigma(logs[c].diff()) for c in JUMP_PARAMS}})
may = json.loads((OUT / "events/2024-05.json").read_text())                        # used in the text next to the live panel
m_json = json.loads((OUT / "metrics.json").read_text())
save("metrics.json", {**m_json, "may_model": may["values"]["model_dst"], "may_dst": may["values"]["Dst"], "model_rmse": float(((model - df.Dst) ** 2).mean() ** 0.5),
                      "model_rmse_intense": float(((model - df.Dst)[df.Dst < -100] ** 2).mean() ** 0.5)})

# ---- comparisons
keep = ["flagged_%", "icme_recall", "icme_recall_by_chance", "storm_recall", "intense_storm_recall"]
algo = pd.read_csv("results/algorithm_comparison.csv")
stat_row = sens[(sens.detector == "statistical") & (sens.k == K)].assign(algorithm="statistical")
unseen = pd.read_csv("results/detector_comparison.csv")
save("comparison.json", {
    "algorithms": pd.concat([stat_row, algo])[["algorithm"] + keep].to_dict("records"),
    "thresholds": sens[sens.detector == "either"][["k"] + keep].to_dict("records"),
    "unseen": unseen[["built_on", "period", "detector"] + keep].to_dict("records"),
})

# ---- real samples for the explanations
detector = detect(df)
assert (detector.anomaly == flags.statistical).all()
med, mad = df.V.median(), (df.V - df.V.median()).abs().median()
month = df["2017-09-01":"2017-09-30 23:00"]
roll = df.V.rolling("27D", center=True, min_periods=168).median()
phys = hourly_physics(df)
calm = df[(code == 0) & df.V.notna() & df.Tp.notna()].sample(700, random_state=4)
odd = pd.Timestamp("2024-05-13 21:00")                      # flagged by Isolation Forest only, inside a catalogue ICME
assert code[odd] == 2 and ((icmes.start <= odd) & (icmes.end >= odd)).any()
middle = (((calm.V - calm.V.median()) / calm.V.std()) ** 2 + ((np.log10(calm.Tp) - np.log10(calm.Tp).median()) / np.log10(calm.Tp).std()) ** 2)
ordinary = middle[features(df).loc[calm.index].notna().all(axis=1)].idxmin()      # a typical hour that nothing flagged

# the final Isolation Forest: its real trees, and what it says about these two hours
x = features(df)
forests = fit_forests(x)
score = anomaly_scores(forests, x).mean(axis=1)
limit = threshold_for(score, int(flags.statistical.sum()))
assert ((score >= limit) == flags.isolation_forest).all()
live = json.loads((OUT / "live.json").read_text())
check = pd.Timestamp("2024-05-11 00:00")                                            # step10_live.py compares this score, to be sure it fitted the same forest
save("live.json", {**live, "ml_limit": float(limit), "ml_check": [f"{check:%Y-%m-%dT%H:%M}", float(score[check])], "sklearn": sklearn.__version__})
expected = 2 * (np.log(255) + 0.5772156649) - 2 * 255 / 256                        # c(n) for the 256 hours each tree sees


def shape(tree, node=0, depth=0):
    """Left and right branch of a real tree as nested lists, 0 = end; only the first levels are drawn."""
    if tree.children_left[node] < 0 or depth == 6:
        return 0
    return [shape(tree, tree.children_left[node], depth + 1), shape(tree, tree.children_right[node], depth + 1)]


def verdict(t):
    return {"time": stamp(t), "score": round(float(score[t]), 3), "questions": round(float(-np.log2(score[t]) * expected), 1)}


# the same algorithm on two measurements only, so that its questions can be drawn
two = pd.concat([calm, df.loc[[odd]]])
two = pd.DataFrame({"V": two.V, "logT": np.log10(two.Tp)})
small_forest = IsolationForest(n_estimators=200, max_samples=256, random_state=0).fit(two.to_numpy())


def questions(tree, point):
    node, asked = 0, []
    while tree.children_left[node] >= 0:
        a, value = int(tree.feature[node]), float(tree.threshold[node])
        asked.append([a, round(value, 4)])
        node = tree.children_left[node] if point[a] <= value else tree.children_right[node]
    return asked, int(tree.n_node_samples[node])


games = []
for est, rows_used in zip(small_forest.estimators_, small_forest.estimators_samples_):
    if len(two) - 1 in rows_used and two.index.get_loc(ordinary) in rows_used:
        q_odd, n_odd = questions(est.tree_, two.loc[odd].to_numpy())
        q_ord, n_ord = questions(est.tree_, two.loc[ordinary].to_numpy())
        if n_odd == 1 and n_ord > 1:
            games.append((len(q_odd), q_odd, q_ord, n_ord, rows_used))
games.sort(key=lambda g: g[0])
_, q_odd, q_ord, n_ord, rows_used = games[len(games) // 2]                         # the median game, not the best looking one
seen = two.iloc[sorted(set(rows_used))]
forest = {"trees": [shape(t.tree_) for t in forests[0].estimators_[:60]], "n_trees": 200, "limit": round(float(limit), 3), "expected": round(float(expected), 3),
          "odd": verdict(odd), "ordinary": verdict(ordinary),
          "game": {"V": numbers(seen.V, 0), "logT": numbers(seen.logT, 3), "odd": q_odd, "ordinary": q_ord, "crowd": n_ord,
                   "ordinary_point": [float(two.V[ordinary]), round(float(two.logT[ordinary]), 3)]}}
days = pd.DataFrame({"start": pd.date_range("2024-01-01", "2024-12-31")})
days["end"] = days.start + pd.Timedelta("23h59min")
peak = month.V.idxmax()
before = df.V["2017-09-07 15:00":"2017-09-07 21:00"]

density = df.Np.dropna()
jump = df["2015-03-16 18:00":"2015-03-17 16:00"]
hist = lambda x, lo, hi: (np.histogram(x, bins=48, range=(lo, hi))[0] / len(x)).round(5).tolist()


def example(start, detector):
    r = cat[(cat.start == pd.Timestamp(start)) & (cat.detected_by == detector)].iloc[0]
    return {"start": stamp(r.start), "end": stamp(r.end), "type": r.type, "median_T_ratio": r.median_T_ratio, "min_Bz": r.min_Bz, "max_V": r.max_V,
            **block(df[r.start - pd.Timedelta("24h"):r.end + pd.Timedelta("24h")]), "T_ratio": numbers(phys.t_ratio[r.start - pd.Timedelta("24h"):r.end + pd.Timedelta("24h")], 2)}


save("explainer_samples.json", {
    "speed": {"t0": stamp(month.index[0]), "V": numbers(month.V, 0), "median": med, "mad": mad, "sigma": MAD_TO_SIGMA * mad, "rolling": numbers(roll[month.index], 0),
              "flag": "".join(flags.statistical[month.index].astype(int).astype(str))},
    "giants": {"ordinary": numbers(before, 0), "storm": float(month.V[peak])},
    "forest": forest,
    "labelled_days": "".join(overlaps(days, icmes).any(axis=1).astype(int).astype(str)),
    "cloud": {"V": numbers(calm.V, 0), "logT": numbers(np.log10(calm.Tp), 3), "odd": {"V": df.V[odd], "logT": round(float(np.log10(df.Tp[odd])), 3), "T": df.Tp[odd],
              "time": stamp(odd), "t_ratio": round(float(phys.t_ratio[odd]), 2)}},
    "density": {"raw": hist(density, 0, 40), "log": hist(np.log10(density), -0.4, 1.9)},
    "jump": {"t0": stamp(jump.index[0]), "hit": int(np.flatnonzero(detector.jump_flag[jump.index])[0]), **{c: numbers(jump[c], 1) for c in ("V", "Np", "B")}},
    "only_stat": example("2023-02-21 08:00", "statistical"), "only_ml": example("2005-01-31 18:00", "isolation_forest"),
})
