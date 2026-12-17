"""Step 9: compare with NASA DONKI, the event database kept by space weather forecasters.

Downloads shocks (IPS) and high-speed streams (HSS) seen at Earth once, then compares them with our results.

    python step9_nasa_donki.py
"""
import json
import time
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import pandas as pd

from src.validate import random_shifts

URL = "https://ccmc.gsfc.nasa.gov/DONKI/WS/get/{}?startDate={:%Y-%m-%d}&endDate={:%Y-%m-%d}"
FILE = Path("data/catalogs/nasa_donki.csv")
HOURS = pd.Timedelta("3h")


def download():
    rows = []
    for start in pd.date_range("2010-01-01", "2026-01-10", freq="59D"):      # the server allows 60 days per request
        for kind in ("IPS", "HSS"):
            text = urlopen(URL.format(kind, start, start + pd.Timedelta("58D")), timeout=120).read().decode()
            for e in json.loads(text or "[]"):
                if kind == "HSS" or e["location"] == "Earth":
                    linked = {x["activityID"].split("-")[3] for x in e.get("linkedEvents") or []}
                    rows.append({"kind": kind, "time": e["eventTime"].rstrip("Z"), "linked": " ".join(sorted(linked)),
                                 "instruments": ", ".join(i["displayName"] for i in e.get("instruments") or [])})
            time.sleep(0.3)
    return pd.DataFrame(rows).drop_duplicates()


if not FILE.exists():
    download().to_csv(FILE, index=False)
donki = pd.read_csv(FILE, parse_dates=["time"]).fillna({"linked": ""})
donki = donki[~donki.instruments.str.contains("STEREO", na=False) & (donki.time < "2026-01-10")]     # STEREO is not near Earth
cat = pd.read_csv("results/anomaly_catalogue.csv", parse_dates=["start", "end"])
ours = pd.read_csv("results/shock_like_events.csv", parse_dates=["start", "end"])


def found(times, events, before=HOURS, after=HOURS):
    """For each time: position of the first of our events that overlaps [time - before, time + after], or -1."""
    hit = (events.start.values[None, :] <= (times + after).values[:, None]) & (events.end.values[None, :] >= (times - before).values[:, None])
    return np.where(hit.any(axis=1), hit.argmax(axis=1), -1)


first, hours = ours.start.min().floor("D"), int((cat.end.max() - ours.start.min()) / pd.Timedelta("1h"))
moved = lambda times, k: first + pd.to_timedelta(((times - first) / pd.Timedelta("1h") + k) % hours, unit="h")      # NASA times at the wrong moment, wrapping round
shocks, streams = donki[donki.kind == "IPS"], donki[donki.kind == "HSS"]
rows = []
for name, times, events, after in [("shocks vs our shock-like events", shocks.time, ours, HOURS),
                                   ("shocks vs our anomalies", shocks.time, cat, HOURS),
                                   ("high-speed streams vs our anomalies", streams.time, cat, pd.Timedelta("24h"))]:
    rows.append({"NASA events": name, "n": len(times), "found": (found(times, events, after=after) >= 0).mean(),
                 "by_chance": np.mean([(found(moved(times, k), events, after=after) >= 0).mean() for k in random_shifts(hours)])})
recall = pd.DataFrame(rows).round(3)
recall.to_csv("results/donki_check.csv", index=False)
print(recall.to_string(index=False))

# does our type agree with the cause NASA gives? Only events that fall in one of our intervals
cause = np.where(shocks.linked.str.contains("CME"), "shock from a CME", "shock without a CME")
at = np.concatenate([found(shocks.time, cat), found(streams.time, cat, after=pd.Timedelta("24h"))])
label = np.concatenate([cause, np.full(len(streams), "high-speed stream")])
types = pd.crosstab(label[at >= 0], cat.type.to_numpy()[at[at >= 0]], rownames=["NASA"], colnames=["ours"])
types.to_csv("results/donki_types.csv")
print("\n" + types.to_string())

recent = ours[(ours.start >= "2021") & (ours.start < "2026")]       # years in which DONKI lists many shocks
confirmed = [((shocks.time >= s - HOURS) & (shocks.time <= e + HOURS)).any() for s, e in zip(recent.start, recent.end)]
print(f"\nour shock-like events 2021-2025: {len(recent)}, listed as shocks by NASA: {np.mean(confirmed):.1%}")

# are the shocks we miss weak ones? strength = speed jump from the 3 h before to the 3 h after
df = pd.read_csv("data/processed/omni_hourly_clean.csv", index_col=0, parse_dates=True)
hour = pd.Timedelta("1h")
jump = [df.V[t + hour:t + 4 * hour].median() - df.V[t - 4 * hour:t - hour].median() for t in shocks.time]
strength = pd.DataFrame({"speed_jump": pd.cut(jump, [-np.inf, 25, 50, 100, np.inf], labels=["< 25 km/s", "25-50", "50-100", "> 100"]),
                         "found_as_shock": found(shocks.time, ours) >= 0,
                         "anomaly_within_24h": found(shocks.time, cat, after=24 * hour) >= 0})
strength = strength.groupby("speed_jump", observed=True).agg(n=("found_as_shock", "size"), found_as_shock=("found_as_shock", "mean"),
                                                             anomaly_within_24h=("anomaly_within_24h", "mean")).round(2)
strength.to_csv("results/donki_shock_strength.csv")
print("\n" + strength.to_string())

# ICME candidates are missing from the ICME catalogue: did NASA record a CME shock in the day before?
cme = shocks[shocks.linked.str.contains("CME")].time
candidates = cat[(cat.type == "ICME candidate") & (cat.start >= "2010")].copy()
candidates["nasa_cme_shock"] = [", ".join(cme[(cme >= s - 24 * hour) & (cme <= s + HOURS)].astype(str)) for s in candidates.start]
candidates[["start", "end", "max_V", "max_B", "median_T_ratio", "min_dst", "nasa_cme_shock"]].to_csv("results/icme_candidates_vs_nasa.csv", index=False)
print("\n" + candidates[["start", "end", "max_B", "median_T_ratio", "min_dst", "nasa_cme_shock"]].to_string(index=False))
