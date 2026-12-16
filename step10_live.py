"""Step 10: is the solar wind unusual right now, and what will Dst do next?

Runs the statistical detector and the Dst model, unchanged, on the last 24 hours of NOAA real-time data.
The website does the same in site/live.js, because GitHub Pages cannot run Python.

    python step10_live.py
"""
import json
from urllib.request import urlopen

import numpy as np
import pandas as pd

from src.dst_model import predict_dst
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
    complete = h[["V", "Np", "Bz"]].dropna().index
    return h[complete[0]:complete[-1]]                     # the first and the newest hour must be complete


def forecast_dst(h, first_dst):
    """Dst model started from the observed Dst of the first hour; one hour further than h (pressure stays as it is)."""
    ahead = h.reindex(h.index.append(h.index[-1:] + HOUR))
    ahead.loc[ahead.index[-1], "Pdyn"] = h.Pdyn.iloc[-1]
    return predict_dst(ahead, start=first_dst - 7.26 * np.sqrt(h.Pdyn.iloc[0]) + 11)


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

    print(h.assign(unusual=res.anomaly, observed_Dst=observed.reindex(h.index), model_Dst=dst.reindex(h.index)).round(1).to_string())
    now = res.iloc[-1]
    outside = [c[2:] for c in res.filter(like="z_") if abs(now[c]) > K]
    print(f"\nSolar wind: {'UNUSUAL' if now.anomaly else 'normal'}" + (f", outside the normal zone: {', '.join(outside)}" if outside else "") + (", shock-like jump" if now.jump_flag else ""))
    print(f"Dst model for {dst.index[-1]:%d %b %H:%M} UTC: {dst.iloc[-1]:.0f} nT (storm: below -50 nT)")
    print(f"Average error over these hours: {(dst - observed).iloc[1:].abs().mean():.0f} nT")
    print("Not an official forecast. How often the live version is right has not been measured.")
