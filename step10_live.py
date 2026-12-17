"""Step 10: is the solar wind unusual right now, and what will Dst do next?

Runs both detectors and the Dst model, unchanged, on the last 24 hours of NOAA real-time data.
On the website the browser runs the statistical detector and the Dst model itself (site/live.js). Isolation Forest needs Python,
so GitHub runs this script every hour (.github/workflows/pages.yml) and the page reads the file it writes.

    python step10_live.py
    python step10_live.py site/data/live_ml.json      (also save what Isolation Forest says)
"""
import json
import sys
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import pandas as pd

from src.dst_model import predict_dst
from src.ml_detector import anomaly_scores, features, fit_forests
from src.stat_detector import K, detect

NOAA = "https://services.swpc.noaa.gov/"
L1_KM = 1.5e6          # distance from the spacecraft to Earth
MIN_MINUTES = 15       # an hour needs at least this many minutes of data
HOUR = pd.Timedelta("1h")


def get(path):
    return pd.DataFrame(json.load(urlopen(NOAA + path, timeout=60)))


def minutes(table, names):
    """Good minutes of the spacecraft that NOAA marks as active, with our column names."""
    t = table[table.active.astype(bool) & (table.overall_quality.fillna(0) == 0)]
    t = t.set_index(pd.to_datetime(t.time_tag))[list(names)].rename(columns=names).apply(pd.to_numeric)
    return t[~t.index.duplicated()].sort_index()


def hourly_at_earth(wind, mag):
    """Minutes at the spacecraft -> hourly means at Earth. Every minute is moved by distance / speed."""
    m = wind.join(mag, how="outer")
    m[["V", "Np", "Tp", "B"]] = m[["V", "Np", "Tp", "B"]].where(lambda x: x > 0)
    speed = m.V.dropna().rolling(31, min_periods=1).median().reindex(m.index).ffill().bfill()       # about the last half hour
    hour = (m.index + pd.to_timedelta((L1_KM / speed).to_numpy(), unit="s")).floor("h")
    g = m.groupby(hour)
    h = g.mean().where(g.count() >= MIN_MINUTES).asfreq("h")
    h["Pdyn"] = 2e-6 * h.Np * h.V ** 2                     # nPa, the OMNI formula when helium is not measured
    h["beta"] = (4.16e-5 * h.Tp + 5.34) * h.Np / h.B ** 2  # plasma beta, OMNI formula
    complete = h[["V", "Np", "Bz"]].dropna().index
    return h[complete[0]:complete[-1]]                     # the first and the newest hour must be complete


def forecast_dst(h, first_dst):
    """Dst model started from the observed Dst of the first hour; one hour further than h (pressure stays as it is)."""
    ahead = h.reindex(h.index.append(h.index[-1:] + HOUR))
    ahead.loc[ahead.index[-1], "Pdyn"] = h.Pdyn.iloc[-1]
    return predict_dst(ahead, start=first_dst - 7.26 * np.sqrt(h.Pdyn.iloc[0]) + 11)


def live_scores(h, past):
    """Isolation Forest fitted on 30 years of OMNI, as in step 5, applied to the live hours. Returns the scores and the limit for 'unusual'."""
    saved = json.loads(Path("site/data/live.json").read_text())        # limit of the final detector, and the score of one known hour
    x = features(past)
    forests = fit_forests(x)
    known = pd.Timestamp(saved["ml_check"][0])
    score = anomaly_scores(forests, x.loc[[known]]).mean(axis=1)[known]
    if abs(score - saved["ml_check"][1]) > 1e-6:
        raise SystemExit(f"This is not the forest of the report: score {score} instead of {saved['ml_check'][1]}. Use scikit-learn {saved['sklearn']}.")
    return anomaly_scores(forests, features(h)).mean(axis=1), saved["ml_limit"]


if __name__ == "__main__":
    try:
        wind = minutes(get("json/rtsw/rtsw_wind_1m.json"), {"proton_speed": "V", "proton_density": "Np", "proton_temperature": "Tp"})
        mag = minutes(get("json/rtsw/rtsw_mag_1m.json"), {"bt": "B", "bz_gsm": "Bz"})
        kyoto = get("products/kyoto-dst.json")
    except OSError as e:
        raise SystemExit(f"NOAA data is not available right now: {e}")
    observed = pd.to_numeric(kyoto.set_index(pd.to_datetime(kyoto.time_tag)).dst)

    h = hourly_at_earth(wind, mag)
    h = h[h.index.isin(observed.index).argmax():]          # start at the first hour with an observed Dst
    past = pd.read_csv("data/processed/omni_hourly_clean.csv", index_col=0, parse_dates=True)
    res = detect(h, ref=past)                              # "normal" comes from 30 years of OMNI, not from live data
    dst = forecast_dst(h, observed[h.index[0]])
    score, limit = live_scores(h, past)
    ml = score >= limit

    print(h.assign(unusual=res.anomaly, unusual_ML=ml, observed_Dst=observed.reindex(h.index), model_Dst=dst.reindex(h.index)).round(1).to_string())
    now = res.iloc[-1]
    outside = [c[2:] for c in res.filter(like="z_") if abs(now[c]) > K]
    print(f"\nSolar wind: {'UNUSUAL' if now.anomaly else 'normal'}" + (f", outside the normal zone: {', '.join(outside)}" if outside else "") + (", shock-like jump" if now.jump_flag else ""))
    print(f"Isolation Forest: {'no score, data is missing' if np.isnan(score.iloc[-1]) else 'UNUSUAL' if ml.iloc[-1] else 'normal'} (score {score.iloc[-1]:.2f}, unusual from {limit:.2f})")
    print(f"Dst model for {dst.index[-1]:%d %b %H:%M} UTC: {dst.iloc[-1]:.0f} nT (storm: below -50 nT)")
    print(f"Average error over these hours: {(dst - observed).iloc[1:].abs().mean():.0f} nT")
    print("Not an official forecast. How often the live version is right has not been measured.")
    if len(sys.argv) > 1:
        rows = [{"t": f"{t:%Y-%m-%dT%H:%M}", "score": round(s, 4), "flag": bool(s >= limit)} for t, s in score.dropna().items()]
        Path(sys.argv[1]).write_text(json.dumps({"updated": f"{pd.Timestamp.now('UTC'):%Y-%m-%dT%H:%M}", "limit": round(limit, 4), "hours": rows}))
