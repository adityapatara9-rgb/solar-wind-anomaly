"""Numbers, tables and figures of the report. Nothing in the report is typed by hand: main.tex only uses what this writes.

    python report/make_report.py        (run in the project folder)

Writes report/numbers.tex, report/tables/*.tex and report/figures/*. Stops if a number differs from the website.
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image, ImageFilter
from scipy.ndimage import gaussian_filter

sys.path.insert(0, ".")
from src.classify import hourly_physics
from src.dst_model import E_MIN, electric_field, predict_dst
from src.geomagnetic import add_min_dst
from src.load_omni import load_omni
from src.stat_detector import JUMP_PARAMS, K, LEVEL_PARAMS, MAD_TO_SIGMA, detect, log_params, robust_z
from src.validate import load_icmes, overlaps

OUT = Path("report")
H = pd.Timedelta("1h")
for d in ("figures", "tables"):
    (OUT / d).mkdir(parents=True, exist_ok=True)

# website colours; DARK is the same hue, darker, for thin lines and text on white paper
C = {"stat": "#5DCAA5", "ml": "#AFA9EC", "ICME": "#E24B4A", "ICME candidate": "#E88A8A", "SIR": "#EF9F27", "HSS": "#97C459", "Unclassified": "#8a8892", "Dst": "#85B7EB"}
DARK = {"stat": "#1F8A66", "ml": "#6A60CF", "ICME": "#C0302F", "SIR": "#B8730C", "HSS": "#5C8A24", "Dst": "#2F74BD"}
INK, GREY = "#222222", "#666666"
plt.rcParams.update({"font.family": ["Arial", "DejaVu Sans"], "font.size": 8.5, "axes.labelsize": 8.5, "axes.titlesize": 9, "axes.titleweight": "bold",
                     "axes.titlelocation": "left", "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8, "legend.frameon": False, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.edgecolor": "#888888", "axes.linewidth": 0.7, "pdf.fonttype": 42, "savefig.bbox": "tight", "savefig.pad_inches": 0.03})
WIDE = 6.7                                                                          # inches, text width of the report

# ------------------------------------------------------------------ data
read = lambda name, **k: pd.read_csv(f"results/{name}.csv", **k)
df = pd.read_csv("data/processed/omni_hourly_clean.csv", index_col=0, parse_dates=True)
flags = read("flagged_hours", index_col=0, parse_dates=True).reindex(df.index, fill_value=False)
cat = read("anomaly_catalogue", parse_dates=["start", "end"])
cat["storm"] = cat.storm.fillna("none")
icmes = load_icmes(df.index)
storms = read("storms_dst_below_50")
sens, valid, algo, unseen = read("threshold_sensitivity"), read("stat_validation").set_index("config"), read("algorithm_comparison").set_index("algorithm"), read("detector_comparison")
types, why, rules = read("storms_by_type").set_index("type"), read("why_storms").set_index(["type", "had_storm"]), read("classification_check").set_index("truth")
donki, strength = read("donki_check").set_index("NASA events"), read("donki_shock_strength").set_index("speed_jump")
no_bz, candidates = read("dst_link_without_bz").set_index("detector"), read("icme_candidates_vs_nasa", parse_dates=["start", "nasa_cme_shock"])
nasa = pd.read_csv("data/catalogs/nasa_donki.csv", parse_dates=["time"])
site = json.loads(Path("site/data/metrics.json").read_text())
res, phys, model, e_field = detect(df), hourly_physics(df), predict_dst(df), electric_field(df)
final = sens[(sens.detector == "either") & (sens.k == K)].iloc[0]
stat_final = sens[(sens.detector == "statistical") & (sens.k == K)].iloc[0]

# ------------------------------------------------------------------ numbers.tex
N = {}
def half_up(v, d=0):
    """Round like the website: 8.5 -> 9 (Python alone would give 8)."""
    return f"{np.floor(round(abs(v) * 10 ** d, 6) + 0.5) / 10 ** d:.{d}f}"


pct = lambda v, d=0: half_up(v * 100, d) + "\\%"
whole = lambda v: f"{int(round(v)):,}".replace(",", "{,}")
signed = lambda v, d=0: ("$-$" if v < 0 else "") + half_up(v, d)


def put(**items):
    for name, text in items.items():
        assert name.isalpha() and name not in N, name
        N[name] = str(text)


def same(name, text, website):
    """Use the value only if the website shows the same one."""
    assert text == website, f"{name}: report {text}, website {website}"
    put(**{name: text})


years = df.index[-1].year - df.index[0].year
same("nYears", str(years), str(site["years"]))
same("nHours", whole(len(df)), whole(site["hours"]))
same("nEvents", whole(len(cat)), whole(site["intervals"]))
same("nIcmes", whole(len(icmes)), whole(site["icmes"]))
same("nStorms", whole(len(storms)), whole(site["storms"]))
same("nIntense", whole((storms.dst_min < -100).sum()), whole(site["intense_storms"]))
same("flagged", pct(final["flagged_%"] / 100, 1), pct(site["flagged"], 1))
same("icmeRecall", pct(final.icme_recall), pct(site["icme_recall"]))
same("icmeRandom", pct(final.icme_recall_by_chance), pct(site["icme_chance"]))
same("stormRecall", pct(final.storm_recall), pct(site["storm_recall"]))
same("intenseRecall", pct(final.intense_storm_recall), pct(site["intense_recall"]))
same("lift", f"{final.lift:.1f}", f"{site['lift']:.1f}")
both, any_flag = flags.all(axis=1), flags.any(axis=1)
same("nBoth", whole(both.sum()), whole(site["n_both"]))
same("nOnlyStat", whole((flags.statistical & ~both).sum()), whole(site["n_only_stat"]))
same("nOnlyMl", whole((flags.isolation_forest & ~both).sum()), whole(site["n_only_ml"]))
same("jaccard", pct(both.sum() / any_flag.sum()), pct(site["jaccard"]))
same("supplyStorm", f"{why.loc[('ICME', True), 'hours_of_supply']:.0f}", f"{site['supply_storm']:.0f}")
same("supplyCalm", f"{why.loc[('ICME', False), 'hours_of_supply']:.0f}", f"{site['supply_calm']:.0f}")
same("vStorm", f"{why.loc[('ICME', True), 'max_V']:.0f}", f"{site['v_storm']:.0f}")
same("vCalm", f"{why.loc[('ICME', False), 'max_V']:.0f}", f"{site['v_calm']:.0f}")
same("donkiStrong", pct(strength.loc["> 100", "found_as_shock"]), pct(site["donki_strong"]))
same("donkiWeak", pct(strength.loc["< 25 km/s", "found_as_shock"]), pct(site["donki_weak"]))
error = model - df.Dst
same("modelError", f"{(error ** 2).mean() ** 0.5:.0f}", f"{site['model_rmse']:.0f}")
same("modelErrorIntense", f"{(error[df.Dst < -100] ** 2).mean() ** 0.5:.0f}", f"{site['model_rmse_intense']:.0f}")
same("modelCorr", f"{model[model.notna()].corr(df.Dst[model.notna()]):.2f}", f"{site['model_corr']:.2f}")
for short, t in (("Icme", "ICME"), ("Sir", "SIR"), ("Hss", "HSS"), ("Unc", "Unclassified")):
    same(f"share{short}", pct(types.loc[t, "share_with_storm"]), pct(site["types"][t]["storm"]))
    same(f"chance{short}", pct(types.loc[t, "share_by_chance"]), pct(site["types"][t]["chance"]))
    put(**{f"n{short}": whole(types.loc[t, "intervals"])})
pick = lambda period, det="either": unseen[unseen.period.str.startswith(period) & (unseen.detector == det)].iloc[0]
put(seenRecall=pct(pick("2015").icme_recall), unseenRecall=pct(pick("1996").icme_recall), seenStorms=pct(pick("2015").storm_recall), unseenStorms=pct(pick("1996").storm_recall),
    unseenIntense=pct(pick("1996").intense_storm_recall))
put(firstDay=f"{df.index[0].day} {df.index[0]:%B %Y}", lastDay=f"{df.index[-1].day} {df.index[-1]:%B %Y}", cutoff=f"{K:.1f}", madScale=MAD_TO_SIGMA, eMin=E_MIN,
    vMedian=f"{df.V.median():.0f}", bzAtMedian=signed(-E_MIN * 1e3 / df.V.median(), 1),
    nCand=types.loc["ICME candidate", "intervals"], intenseIcme=pct(types.loc["ICME", "share_with_intense_storm"]), intenseSir=pct(types.loc["SIR", "share_with_intense_storm"]),
    nStorm=why.loc[("ICME", True), "intervals"], nCalm=why.loc[("ICME", False), "intervals"], bzStorm=signed(why.loc[("ICME", True), "min_Bz"], 1), bzCalm=signed(why.loc[("ICME", False), "min_Bz"], 1),
    eachFlagged=pct(stat_final["flagged_%"] / 100, 1), eventStormShare=pct(final.share_with_storm, 1), eventStormChance=pct(final.share_by_chance, 1), explained=pct(final.on_icme_or_storm),
    unexplained=pct(1 - final.on_icme_or_storm), liftNoBz=f"{no_bz.loc['either', 'lift']:.1f}", uncShare=pct(types.loc["Unclassified", "intervals"] / len(cat)),
    statIcme=pct(stat_final.icme_recall), mlIcme=pct(algo.loc["isolation_forest", "icme_recall"]),
    hssSirRight=pct(rules.loc["known HSS/SIR", "HSS"] + rules.loc["known HSS/SIR", "SIR"]), icmeRight=pct(rules.loc["known ICME", "ICME candidate"]),
    nShocks=donki.loc["shocks vs our shock-like events", "n"], shocksFound=pct(donki.loc["shocks vs our shock-like events", "found"]), shocksChance=pct(donki.loc["shocks vs our shock-like events", "by_chance"]),
    candNasa=candidates.nasa_cme_shock.notna().sum(), candAfter=len(candidates))

# ICMEs that were missed
hit = overlaps(cat, icmes).any(axis=0)
missed = icmes[~hit]
assert round(hit.mean(), 3) == final.icme_recall
put(nMissed=len(missed), missedDst=signed(missed.dst.median()), missedDeep=(missed.dst < -100).sum(), icmesDeep=(icmes.dst < -100).sum())

# tried and rejected
zj = pd.DataFrame({p: robust_z(log_params(df)[p].diff()) for p in JUMP_PARAMS})
put(jumpAny=pct((zj.abs() > K).any(axis=1).mean()), jumpAll=pct(res.jump_flag.mean(), 1))
r35, g35 = valid.loc["rolling_centered_k3.5"], valid.loc["global_k3.5"]
same("rollIntense", pct(r35.intense_storm_recall), pct(site["rolling_intense35"]))
same("globalIntense", pct(g35.intense_storm_recall), pct(site["global_intense35"]))
put(rollIcme=pct(r35.icme_recall), globalIcme=pct(g35.icme_recall), iqrIcme=pct(valid.loc["iqr_k2.0", "icme_recall"]),
    dbLow=pct(algo.loc["dbscan_eps_1.33", "flagged_%"] / 100, 1), dbHigh=pct(algo.loc["dbscan_eps_0.89", "flagged_%"] / 100), dbIcme=pct(algo.loc["dbscan_eps_1.11", "icme_recall"]),
    lofIcme=pct(algo.loc["lof_20_neighbours", "icme_recall"]), mcdIcme=pct(algo.loc["mcd", "icme_recall"]), mcdIntense=pct(algo.loc["mcd", "intense_storm_recall"]))

# Dst model per event (same windows as the observed minimum)
ev = cat.assign(model=add_min_dst(cat, model).min_dst).dropna(subset=["model"])
storm, said = ev.min_dst < -50, ev.model < -50
put(modelCaught=pct(said[storm].mean()), modelRight=pct(storm[said].mean()))

# data quality
raw = load_omni("data/raw/omni2_hourly.lst")
gap = raw[LEVEL_PARAMS].isna().any(axis=1)
by_year = any_flag.groupby(df.index.year).mean().loc[1996:2025]
v_2003 = df.V["2003-10-28":"2003-11-01"]
put(gapAll=pct(gap.mean(), 1), gapIntense=pct(gap[raw.Dst <= -100].mean(), 1), gapFilled=pct(df.interpolated.mean(), 1), skewNp=f"{df.Np.skew():.1f}", skewTp=f"{df.Tp.skew():.1f}", skewB=f"{df.B.skew():.1f}",
    busiestYear=by_year.idxmax(), busiestShare=pct(by_year.max()), quietYear=by_year.idxmin(), quietShare=pct(by_year.min(), 1), octGap=v_2003.isna().sum(), octHours=len(v_2003))

# case studies
t = lambda s: pd.Timestamp(s)
at = lambda when: cat[(cat.start <= t(when)) & (cat.end >= t(when))].iloc[0]
may, feb, jan = at("2024-05-11"), at("2023-02-21 09:00"), at("2005-01-31 20:00")
assert may.detected_by == "both" and feb.detected_by == "statistical" and jan.detected_by == "isolation_forest"
zmax = lambda iv, c: res.loc[iv.start:iv.end, f"z_{c}"].abs().max()
may_icme = icmes[icmes.start == t("2024-05-10 17:05")].iloc[0]
assert may_icme.magnetic_cloud == 0                                                 # the catalogue says: not a magnetic cloud, so the figure must not say it either
may_w = df[may.start:may.end]
assert res.jump_flag["2024-05-10 17:00"]
put(mayV=f"{may.max_V:.0f}".replace("1006", "1{,}006"), mayB=f"{may.max_B:.0f}", mayNp=f"{may.max_Np:.0f}", mayBz=signed(may.min_Bz, 1), mayHours=may.duration_h, mayDstPlus=f"{df.Dst['2024-05-10 17:00']:.0f}",
    mayLag=f"{(may_w.Dst.idxmin() - t('2024-05-10 17:00')) / H:.0f}", maySupply=int((e_field[may.start:may.end] > E_MIN).sum()), mayP=f"{may.max_Pdyn:.0f}")
same("mayDst", signed(may.min_dst), signed(site["may_dst"]))
same("mayModel", signed(round(model[may.start:may.end].min())), signed(site["may_model"]))
feb_shock = nasa[(nasa.kind == "IPS") & (nasa.time > "2023-02-20") & (nasa.time < "2023-02-21")].iloc[0]
assert "CME" in feb_shock.linked and not overlaps(cat.loc[[feb.name]], icmes).any()
put(febBz=signed(feb.min_Bz, 1), febZ=f"{zmax(feb, 'Bz'):.1f}", febHours=feb.duration_h, febDst=signed(feb.min_dst), febV=f"{feb.max_V:.0f}", febB=f"{feb.max_B:.1f}", febT=f"{feb.median_T_ratio:.1f}",
    febOther=f"{max(zmax(feb, c) for c in ('V', 'Np', 'Tp', 'B')):.1f}", febModel=signed(model[feb.start:feb.end + 12 * H].min()), febShock=f"{feb_shock.time:%H:%M}")
jan_icme = icmes[icmes.start == t("2005-01-31 09:00")].iloc[0]
put(janHours=jan.duration_h, janT=f"{jan.median_T_ratio:.2f}", janV=f"{jan.max_V:.0f}", janZ=f"{max(zmax(jan, c) for c in LEVEL_PARAMS):.2f}", janDst=signed(jan.min_dst), janBz=signed(jan.min_Bz, 1),
    janBeta=f"{df.beta[jan.start:jan.end].median():.2f}")

(OUT / "numbers.tex").write_text("% Written by make_report.py. Do not edit: change the result files and run the script again.\n" +
                                 "".join(f"\\newcommand{{\\{k}}}{{{v}\\xspace}}\n" for k, v in N.items()), encoding="utf-8")

# ------------------------------------------------------------------ tables
def table(name, spec, head, rows):
    body = "\n".join(r if r == r"\midrule" or r.endswith("\\\\") else r + r" \\" for r in rows)
    (OUT / "tables" / f"{name}.tex").write_text(f"\\begin{{tabular}}{{{spec}}}\n\\toprule\n{head} \\\\\n\\midrule\n{body}\n\\bottomrule\n\\end{{tabular}}\n", encoding="utf-8")


score = lambda a: " & ".join([pct(a["flagged_%"] / 100, 1), pct(a.icme_recall), pct(a.icme_recall_by_chance), pct(a.storm_recall), pct(a.intense_storm_recall)])
HEAD = r"Hours flagged & ICMEs caught & If random & Storms caught & Intense storms"
PICK = r"\rowcolor{pick}"
table("methods", "lrrrrr", "Method & " + HEAD, [
    "Statistical detector & " + score(stat_final), "Isolation Forest & " + score(algo.loc["isolation_forest"]), "DBSCAN & " + score(algo.loc["dbscan_eps_1.11"]),
    "LOF & " + score(algo.loc["lof_20_neighbours"]), "MCD & " + score(algo.loc["mcd"]), r"\midrule", f"{PICK} \\textbf{{Statistical or Isolation Forest}} & " + score(final) + r" \\"])
rows = []
for _, r in sens[sens.detector == "either"].iterrows():
    rows.append(f"{PICK} $|z|>{r.k}$ \\textbf{{(my choice)}} & {score(r)} \\\\" if r.k == K else f"$|z|>{r.k}$ & {score(r)}")
table("cutoffs", "lrrrrr", "Cut-off & " + HEAD, rows)
table("unseen", "lrrrr", r"Years & ICMEs caught & If random & Storms caught & Intense storms", [
    f"{label} & {pct(r.icme_recall)} & {pct(r.icme_recall_by_chance)} & {pct(r.storm_recall)} & {pct(r.intense_storm_recall)}" for label, r in (("2015--2026 (built on)", pick("2015")), ("1996--2014 (never seen)", pick("1996")))])
table("types", "lrrrrr", r"Type & Events & Median length & With a storm & By chance & With an intense storm", [
    f"\\textcolor{{{c}}}{{\\rule{{1.4ex}}{{1.4ex}}}}~{n} & {r.intervals:.0f} & {half_up(r.median_hours)} h & {pct(r.share_with_storm)} & {pct(r.share_by_chance)} & {pct(r.share_with_intense_storm, 1)}"
    for n, c in (("ICME", "icme"), ("SIR", "sir"), ("HSS", "hss"), ("Unclassified", "unc"), ("ICME candidate", "cand")) for r in [types.loc[n]]])
v = lambda x, f: "--" if pd.isna(x) else f.format(x)
names = {"both": "both", "statistical": "statistics", "isolation_forest": "ML"}
table("top", "llrlrrrr", r"Start (UTC) & End (UTC) & Hours & Found by & Max $V$ & Max $|B|$ & Min $B_z$ & Min Dst", [
    f"{r.start:%Y-%m-%d %H:%M} & {r.end:%Y-%m-%d %H:%M} & {r.duration_h} & {names[r.detected_by]} & {v(r.max_V, '{:.0f}')} & {v(r.max_B, '{:.1f}')} & {signed(r.min_Bz, 1)} & {signed(r.min_dst)}"
    for r in cat.sort_values("min_dst").head(12).itertuples()])
top = cat.sort_values("min_dst").head(12)
assert (top.type == "ICME").all()                                                   # the caption says so
rejected = [("27-day moving baseline, $|z|>3.5$", r35), ("30-year baseline, $|z|>3.5$", g35), ("Quartile (IQR) fences, 2.0", valid.loc["iqr_k2.0"])]
summary = read("stat_summary")
share = {(r.config, r.k): r["flagged_%"] for _, r in summary.iterrows()}
keys = {"27-day moving baseline, $|z|>3.5$": ("rolling_centered", 3.5), "30-year baseline, $|z|>3.5$": ("global", 3.5), "Quartile (IQR) fences, 2.0": ("iqr", 2.0)}
table("rejected", "lrrrrr", "Statistical method & " + HEAD, [f"{n} & {pct(share[keys[n]] / 100, 1)} & {pct(r.icme_recall)} & {pct(r.icme_recall_by_chance)} & {pct(r.storm_recall)} & {pct(r.intense_storm_recall)}" for n, r in rejected])

# ------------------------------------------------------------------ figures
def save(fig, name):
    fig.savefig(OUT / "figures" / f"{name}.pdf")
    plt.close(fig)


fig, ax = plt.subplots(1, 3, figsize=(WIDE, 1.95), width_ratios=[1, 1, 1.5])
ax[0].hist(df.Np.dropna(), bins=60, range=(0, 40), color=GREY)
ax[0].set(title="(a) Density", xlabel="cm$^{-3}$", ylabel="thousand hours")
ax[1].hist(np.log10(df.Np.dropna()), bins=60, range=(-0.5, 2), color=DARK["stat"])
ax[1].set(title="(b) log$_{10}$ of density", xlabel="log$_{10}$ cm$^{-3}$")
for a in ax[:2]:
    a.yaxis.set_major_formatter(lambda y, _: f"{y / 1000:.0f}")
ax[2].bar(by_year.index, by_year * 100, color=C["stat"], width=0.8)
ax[2].set(title="(c) Flagged hours per year", ylabel="% of hours", xlim=(1995.2, 2025.8))
b = ax[2].twinx()
b.plot(by_year.index, df.B.groupby(df.index.year).median().loc[1996:2025], color=INK, lw=1.4)
b.set_ylabel("median |B| (nT), line")
b.set_ylim(0, 9)
b.spines["right"].set_visible(True)
fig.tight_layout(w_pad=0.8)
save(fig, "data")

fig, ax = plt.subplots(1, 2, figsize=(WIDE, 2.35), width_ratios=[1.12, 1])
M = [("Either of my two", final, INK), ("Isolation Forest", algo.loc["isolation_forest"], C["ml"]), ("Statistical", stat_final, C["stat"]), ("DBSCAN", algo.loc["dbscan_eps_1.11"], "#BBBBBB"), ("LOF", algo.loc["lof_20_neighbours"], "#BBBBBB"), ("MCD", algo.loc["mcd"], "#BBBBBB")]
for i, (n, r, c) in enumerate(M[::-1]):
    ax[0].barh(i, r.icme_recall * 100, color=c, height=0.62)
    ax[0].plot([r.icme_recall_by_chance * 100] * 2, [i - 0.4, i + 0.4], color=C["ICME"], lw=2)
    ax[0].text(r.icme_recall * 100 + 1.5, i, f"{r.icme_recall * 100:.0f}%", va="center", fontsize=8)
ax[0].set_yticks(range(len(M)), [m[0] for m in M[::-1]])
ax[0].set(title="(a) ICMEs caught (red: if random)", xlabel="% of catalogue ICMEs", xlim=(0, 100))
s = sens[sens.detector == "either"].sort_values("k")
for col, c, lab, f in (("icme_recall", INK, "ICMEs caught", 100), ("icme_recall_by_chance", DARK["ICME"], "if random", 100), ("flagged_%", DARK["stat"], "hours flagged", 1)):
    ax[1].plot(s.k, s[col] * f, "o-", color=c, ms=3.5, lw=1.5)
    ax[1].text(4.08, s[col].iloc[-1] * f, lab, color=c, va="center", fontsize=8)
ax[1].axvline(K, color=C["Dst"], lw=8, alpha=0.35, zorder=0)
ax[1].text(K, 103, "my choice", ha="center", fontsize=8, color=DARK["Dst"])
ax[1].set(title="(b) Choice of the cut-off", xlabel="cut-off |z|", ylabel="%", ylim=(0, 108), xlim=(1.9, 5.0), xticks=[2, 2.5, 3, 3.5, 4])
fig.tight_layout(w_pad=1.5)
save(fig, "detectors")

fig, ax = plt.subplots(1, 3, figsize=(WIDE, 2.3), width_ratios=[1.05, 0.8, 1.25])
T = ["ICME", "SIR", "HSS", "Unclassified"]
for i, n in enumerate(T[::-1]):
    r = types.loc[n]
    ax[0].barh(i, r.share_with_storm * 100, color=C[n], height=0.62)
    ax[0].plot([r.share_by_chance * 100] * 2, [i - 0.4, i + 0.4], color=INK, lw=1.8)
    ax[0].text(r.share_with_storm * 100 + 1.5, i, f"{r.share_with_storm * 100:.0f}%", va="center", fontsize=8)
ax[0].set_yticks(range(4), T[::-1])
ax[0].set(title="(a) Events with a storm", xlabel="% (black line: chance)", xlim=(0, 62))
for i, (had, n) in enumerate(((False, "no storm"), (True, "storm"))):
    h = why.loc[("ICME", had), "hours_of_supply"]
    ax[1].bar(i, h, color=C["ICME"] if had else "#C9C7CE", width=0.6)
    ax[1].text(i, h + 0.25, f"{h:.0f} h", ha="center", fontsize=8.5, fontweight="bold")
ax[1].set_xticks([0, 1], ["without\na storm", "with\na storm"])
ax[1].set(title="(b) ICMEs: energy", ylabel="median hours of supply", ylim=(0, 12))
for n in ["Unclassified", "HSS", "SIR", "ICME"]:
    g = cat[cat.type == n]
    ax[2].scatter(g.min_Bz, g.min_dst, s=4, color=C[n], alpha=0.65, lw=0, label=n, rasterized=False)
ax[2].axhline(-50, color=INK, lw=0.8, ls="--")
ax[2].set(title="(c) Deeper Bz, deeper Dst", xlabel="lowest Bz (nT)", ylabel="lowest Dst (nT)")
ax[2].legend(markerscale=2.2, handletextpad=0.1, loc="lower right", borderaxespad=0.1)
fig.tight_layout(w_pad=0.9)
save(fig, "storms")

fig, ax = plt.subplots(1, 2, figsize=(WIDE, 2.3), width_ratios=[1, 1.1])
L = ["< 25", "25–50", "50–100", "> 100"]
ax[0].bar(range(4), strength.found_as_shock * 100, color=DARK["Dst"], width=0.62)
for i, r in enumerate(strength.itertuples()):
    ax[0].text(i, r.found_as_shock * 100 + 2, f"{r.found_as_shock * 100:.0f}%", ha="center", fontsize=8.5, fontweight="bold")
ax[0].set_xticks(range(4), [f"{a}\nn = {n}" for a, n in zip(L, strength.n)])
ax[0].set(title="(a) NASA shocks found", xlabel="speed jump (km/s)", ylabel="% found", ylim=(0, 102))
ax[1].plot([-430, 30], [-430, 30], color="#999999", lw=0.9)
for n in ["Unclassified", "HSS", "SIR", "ICME"]:
    g = ev[ev.type == n]
    ax[1].scatter(g.min_dst, g.model, s=4, color=C[n], alpha=0.65, lw=0, label=n)
m = ev.loc[may.name]
ax[1].annotate("May 2024", (m.min_dst, m.model), (-395, -130), fontsize=8, arrowprops={"arrowstyle": "-", "lw": 0.7})
ax[1].text(-425, -395, "perfect", fontsize=8, color="#777777", rotation=26, va="bottom")
ax[1].set(title="(b) Lowest Dst of each event", xlabel="observed (nT)", ylabel="model (nT)", xlim=(-440, 45), ylim=(-440, 45))
ax[1].legend(markerscale=2.2, handletextpad=0.1, loc="lower right", borderaxespad=0.1)
fig.tight_layout(w_pad=1.5)
save(fig, "checks")


def panels(a, b, rows, height, strip=0.34):
    w = df[a:b]
    fig, axes = plt.subplots(len(rows) + 1, 1, figsize=(WIDE, height), sharex=True, height_ratios=[strip] + [1] * len(rows))
    for y, c in ((1, "statistical"), (0, "isolation_forest")):                      # which detector flagged which hour
        for s in w.index[flags.loc[w.index, c]]:
            axes[0].barh(y, 1 / 24, left=mdates.date2num(s), height=0.8, color=C["stat" if y else "ml"], align="center", lw=0)
    axes[0].set_ylim(-0.6, 1.6)
    axes[0].set_yticks([0, 1], ["ML", "Statistics"])
    axes[0].tick_params(length=0)
    axes[0].spines[["left", "bottom"]].set_visible(False)
    for ax, (label, draw) in zip(axes[1:], rows):
        draw(ax, w)
        ax.set_ylabel(label)
        ax.margins(y=0.12)
        ax.grid(axis="x", color="#eeeeee", lw=0.6)
        ax.set_axisbelow(True)
    axes[-1].set_xlim(w.index[0], w.index[-1])
    axes[-1].set_xlabel("UTC")
    fig.align_ylabels(axes[1:])
    return fig, axes


half = 0.5 * H                                                                      # OMNI hour 17 is the mean of 17:00 to 18:00
def line(col, color=INK, zero=False, log=False, level=None):
    def draw(ax, w):
        ax.plot(w.index + half, w[col], color=color, lw=1.2)
        if zero:
            ax.axhline(0, color="#999999", lw=0.7)
        if level:
            ax.axhline(level, color=C["ICME"], lw=0.8, ls="--")
        if log:
            ax.set_yscale("log")
    return draw


def dst_rows(ax, w):
    line("Dst", DARK["Dst"], level=-50)(ax, w)
    ax.plot(w.index + half, model[w.index], color=GREY, lw=1, ls=":")


# main figure: anatomy of the May 2024 storm
fig, axes = panels("2024-05-10 00:00", "2024-05-13 23:00", [("V (km/s)", line("V")), ("Np (cm$^{-3}$)", line("Np")), ("Tp (K)", line("Tp", log=True)), ("|B| (nT)", line("B")), ("Bz (nT)", line("Bz", DARK["SIR"], zero=True)), ("Dst (nT)", dst_rows)], 5.4)
arrive, start, end = may_icme.start, may_icme.icme_start, may_icme.end
second = icmes[icmes.start == t("2024-05-12 09:17")].iloc[0]
for ax in axes[1:]:
    ax.axvspan(may.start, may.end + H, color=C["ICME"], alpha=0.09, lw=0)
    ax.axvspan(arrive, start, color=C["SIR"], alpha=0.38, lw=0)
    ax.axvline(arrive, color=C["ICME"], lw=1.2)
    ax.axvline(end, color=GREY, lw=0.8, ls=":")
    ax.axvline(second.icme_start, color=GREY, lw=0.8, ls=":")
a = axes[1]
a.set_ylim(350, 1290)
a.text(arrive - 1.2 * H, 1175, "shock", ha="right", color=DARK["ICME"], fontweight="bold")
a.text(arrive + 1.5 * H, 1175, "sheath", ha="left", color=DARK["SIR"], fontweight="bold", rotation=0)
a.text(start + 22 * H, 1175, "ICME ejecta", ha="center", color=DARK["ICME"], fontweight="bold")
a.text(second.icme_start + 13 * H, 1175, "second ICME", ha="center", color=GREY, fontweight="bold")
low = may_w.Dst.idxmin()
axes[6].annotate(f"Dst drop to −{abs(may.min_dst):.0f} nT", (low + half, may.min_dst), (low + 9 * H, may.min_dst + 22), fontweight="bold", color=DARK["Dst"], arrowprops={"arrowstyle": "-", "color": DARK["Dst"], "lw": 0.8})
axes[6].text(t("2024-05-12 10:00"), -330, "dotted: Dst model", color=GREY)
axes[6].set_ylim(-450, 110)
peak = may_w.Bz.idxmin()
axes[5].annotate(f"−{abs(may.min_Bz):.0f} nT", (peak + half, may.min_Bz), (peak + 13 * H, may.min_Bz + 3), color=DARK["SIR"], fontweight="bold", arrowprops={"arrowstyle": "-", "color": DARK["SIR"], "lw": 0.8})
axes[-1].xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 12]))
axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%d May\n%H:%M"))
fig.subplots_adjust(hspace=0.12)
save(fig, "may2024")


def band(col, color=INK):
    """The value with the normal zone |z| <= k of the statistical detector."""
    x = log_params(df)[col]
    med, sig = x.median(), MAD_TO_SIGMA * (x - x.median()).abs().median()
    lo, hi = med - K * sig, med + K * sig
    if col in ("Np", "Tp", "B"):
        lo, hi = 10 ** lo, 10 ** hi

    def draw(ax, w):
        line(col, color)(ax, w)
        bottom, top = ax.get_ylim()
        ax.axhspan(max(lo, bottom - 10 * (top - bottom)), min(hi, top + 10 * (top - bottom)), color=C["stat"], alpha=0.16, lw=0)
        ax.set_ylim(min(bottom, lo) if lo > bottom - 0.5 * (top - bottom) else bottom, max(top, hi * 1.04) if hi < top + 0.5 * (top - bottom) else top)
    return draw


def expected(ax, w):
    ax.plot(w.index + half, phys.t_ratio[w.index], color=DARK["ml"], lw=1.3)
    ax.axhline(1, color="#999999", lw=0.7)
    ax.axhline(0.5, color=C["ICME"], lw=0.8, ls="--")
    ax.set_yscale("log")
    ax.set_yticks([0.1, 0.5, 3], ["0.1", "0.5", "3"])
    ax.minorticks_off()


for name, iv, rows, a, b in (("feb2023", feb, [("V (km/s)", band("V")), ("Bz (nT)", band("Bz", DARK["SIR"])), ("Dst (nT)", line("Dst", DARK["Dst"], level=-50))], "2023-02-20 08:00", "2023-02-22 08:00"),
                             ("jan2005", jan, [("V (km/s)", band("V")), ("Tp ratio", expected), ("Dst (nT)", line("Dst", DARK["Dst"], level=-50))], "2005-01-31 00:00", "2005-02-02 12:00")):
    fig, axes = panels(a, b, rows, 2.85, strip=0.5)
    for ax in axes[1:]:
        ax.axvspan(iv.start, iv.end + H, color=C["stat" if name == "feb2023" else "ml"], alpha=0.22 if name != "feb2023" else 0.3, lw=0)
    if name == "feb2023":
        for ax in axes[1:]:
            ax.axvline(feb_shock.time, color=C["ICME"], lw=1)
        axes[3].annotate("NASA: shock from a CME", (feb_shock.time, 0.3), (6, 0), xycoords=("data", "axes fraction"), textcoords="offset points", color=DARK["ICME"], fontsize=8)
        axes[3].set_ylim(-62, 22)
    else:
        for ax in axes[1:]:
            ax.axvline(jan_icme.start, color=C["ICME"], lw=1)
        axes[3].set_ylim(-62, 12)
        axes[3].annotate("ICME arrives (catalogue)", (jan_icme.start, 0.3), (6, 0), xycoords=("data", "axes fraction"), textcoords="offset points", color=DARK["ICME"], fontsize=8)
    axes[-1].xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 12]))
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%d %b %H:%M"))
    fig.subplots_adjust(hspace=0.16)
    save(fig, name)

# ------------------------------------------------------------------ cover: every event is a ray around the Sun
PAGE, DPI, CENTRE, SUN_R, BASE, CM_PER_NT = (21.0, 29.7), 250, (10.5, 13.75), 3.45, 4.75, 4.9 / 422     # lengths in cm
fig = plt.figure(figsize=(PAGE[0] / 2.54, PAGE[1] / 2.54), facecolor="black")
ax = fig.add_axes([0, 0, 1, 1])
ax.set(xlim=(0, PAGE[0]), ylim=(0, PAGE[1]))
ax.axis("off")
turn = lambda time: 2 * np.pi * ((time - df.index[0]) / (df.index[-1] - df.index[0]) * 0.975 + 0.0125)     # clockwise from the top, with a small gap there
at_angle = lambda angle, r: (CENTRE[0] + r * np.sin(angle), CENTRE[1] + r * np.cos(angle))
for limit in (100, 200, 300, 400):
    ax.add_patch(plt.Circle(CENTRE, BASE + limit * CM_PER_NT, fill=False, color="white", alpha=0.13, lw=0.5))
    ax.text(CENTRE[0], CENTRE[1] + BASE + limit * CM_PER_NT, f"\u2212{limit}", color="white", alpha=0.5, fontsize=5.5, ha="center", va="center", bbox=dict(fc="black", ec="none", pad=0.8))
for kind in ("Unclassified", "HSS", "SIR", "ICME candidate", "ICME"):
    for e in cat[cat.type == kind].itertuples():
        depth = max(-e.min_dst, 0) if e.min_dst == e.min_dst else 0
        ax.plot(*zip(at_angle(turn(e.start), BASE), at_angle(turn(e.start), BASE + 0.07 + depth * CM_PER_NT)), color=C[kind], lw=0.5 + min(depth, 300) / 220, alpha=0.95, solid_capstyle="round")
for year in range(1996, 2026, 3):
    angle = turn(pd.Timestamp(year, 1, 1) + H)
    ax.text(*at_angle(angle, BASE - 0.36), year, color="white", alpha=0.75, fontsize=6.5, ha="center", va="center")
for e, dx, dy, va in ((cat.loc[cat.min_dst.idxmin()], 0, -0.2, "top"), (may, -0.25, 0.18, "center")):
    x, y = at_angle(turn(e.start), BASE + 0.07 - e.min_dst * CM_PER_NT)
    ax.text(x + dx, y + dy, f"{e.start:%B %Y}\n\u2212{-e.min_dst:.0f} nT", color="white", fontsize=7.5, fontweight="bold", ha="right", va=va, linespacing=1.25)
fig.savefig(OUT / "figures" / "cover.png", dpi=DPI, facecolor="black", bbox_inches=None)
plt.close(fig)
rays = Image.open(OUT / "figures" / "cover.png").convert("RGB")
(OUT / "figures" / "cover.png").unlink()
light = np.asarray(rays, float)
for radius, strength in ((5, 0.45), (22, 0.6), (90, 0.7)):                         # glow
    light = light + strength * np.asarray(rays.filter(ImageFilter.GaussianBlur(radius)), float)
light /= np.maximum(light.max(axis=2, keepdims=True) / 255, 1)                         # keep the colour where the glow is too bright
rng = np.random.default_rng(1)                                                      # stars: decoration only, the same sky every run
sky = np.zeros(light.shape)
for count, low, high, width in ((1500, 25, 120, 0.8), (170, 120, 260, 1.2), (34, 300, 480, 1.9)):      # many faint stars, a few bright ones with a glow
    layer = np.zeros(light.shape)
    tint = np.array([[255, 255, 255], [185, 210, 255], [255, 222, 180]])[rng.integers(0, 3, count)] / 255
    layer[rng.integers(0, layer.shape[0], count), rng.integers(0, layer.shape[1], count)] = tint * rng.uniform(low, high, count)[:, None]
    for sigma, share in ((width, 1), (width * 4, 0.16), (width * 11, 0.05)):        # point, glow, wide glow
        sky += gaussian_filter(layer, (sigma, sigma, 0)) * 2 * np.pi * sigma ** 2 * share
ys, xs = np.indices(light.shape[:2])
sky[np.hypot(ys / DPI * 2.54 - PAGE[1] + CENTRE[1], xs / DPI * 2.54 - CENTRE[0]) < BASE] = 0      # none between the Sun and the rays
light = np.maximum(light, sky)
disc = 0.389                                                                        # radius of the Sun in NASA's picture, as a share of its width
size = int(SUN_R / disc / 2.54 * DPI)
sun = np.asarray(Image.open("site/assets/sun.webp").convert("RGB").resize((size, size), Image.LANCZOS), float)
far = np.hypot(*(np.indices((size, size)) / size - 0.5)) / disc                     # 1 = edge of the Sun
sun *= np.clip((1.27 - far) / 0.22, 0, 1)[..., None] ** 1.5                         # fade out before the edge of the picture
top, left = int((PAGE[1] - CENTRE[1]) / 2.54 * DPI) - size // 2, int(CENTRE[0] / 2.54 * DPI) - size // 2
part = light[top:top + size, left:left + size]
part[:] = np.where(far[..., None] < 1, sun, part + sun)
halo = np.exp(-np.maximum(np.hypot(ys - top - size / 2, xs - left - size / 2) / (SUN_R / 2.54 * DPI) - 1, 0) * 2.2)     # warm light around the Sun
light += (halo * (halo < 1))[..., None] * np.array([95, 38, 6])
Image.fromarray(np.clip(light, 0, 255).astype("uint8")).save(OUT / "figures" / "cover.jpg", quality=90)

print(f"{len(N)} numbers, {len(list((OUT / 'tables').iterdir()))} tables, {len(list((OUT / 'figures').iterdir()))} figures; all shared numbers match the website")
for k, x in N.items():
    print(f"  {k:18s} {x}")
