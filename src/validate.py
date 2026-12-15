"""Reference event lists and event-level matching.

Three reference lists:
- Richardson & Cane ICME catalogue (doi:10.7910/DVN/C2MHTH): disturbance (shock) time -> ICME end
- geomagnetic storms from our own Dst: runs of Dst < -50 nT
- high-speed streams / SIRs during storms (Pedersen et al.), only used to test the classification rules
"""
import numpy as np
import pandas as pd

from src.stat_detector import to_intervals


def load_icmes(index):
    """Richardson & Cane ICMEs that lie completely inside the time range of index."""
    x = pd.read_excel("data/catalogs/richardson_cane_icme.xlsx", header=None, dtype=str, skiprows=1)
    t = lambda col: pd.to_datetime(x[col].str.strip().str[:15], format="%Y/%m/%d %H%M")  # drops '(A)'-style suffixes
    icmes = pd.DataFrame({
        "start": t(0),                 # disturbance: shock/sheath arrival, so the sheath counts as part of the event
        "icme_start": t(1),
        "end": t(2),
        "quality": x[9].str[0].astype(int),   # 1 = clear ICME ... 3 = weak
        "magnetic_cloud": x[14].str[0].astype(int),
        "dst": pd.to_numeric(x[15].str.extract(r"(-?\d+)")[0]),
    })
    return icmes[(icmes.start >= index[0]) & (icmes.end <= index[-1])].reset_index(drop=True)


def load_hss():
    """High-speed streams / SIRs that were active during a storm (Pedersen et al., doi:10.5281/zenodo.22142430)."""
    with open("data/catalogs/storm_drivers_1996_2026.txt", encoding="utf-8") as f:
        lines = [line.split() for line in f]
    rows = [r[5:7] for r in lines if len(r) == 15 and r[0].isdigit() and r[5][0].isdigit()]   # columns 6, 7 = HSS/SIR start, end
    return pd.DataFrame(rows, columns=["start", "end"]).drop_duplicates(ignore_index=True).apply(pd.to_datetime, format="%Y%m%dT%H%M")


def storm_list(dst, threshold=-50, merge_gap_h=12):
    """Each run of Dst < threshold (runs closer than merge_gap_h joined) is one storm."""
    iv = to_intervals(dst < threshold, max_gap=merge_gap_h, min_len=1)
    iv["dst_min"] = [dst[s:e].min() for s, e in zip(iv.start, iv.end)]
    iv["dst_min_time"] = [dst[s:e].idxmin() for s, e in zip(iv.start, iv.end)]
    return iv


def overlaps(a, b):
    """Boolean matrix [len(a), len(b)]: interval a_i overlaps interval b_j."""
    return ((a.start.values[:, None] <= b.end.values[None, :]) &
            (a.end.values[:, None] >= b.start.values[None, :]))


def evaluate(detected, icmes, storms, storm_lead_h=12):
    """storm_lead_h: Dst responds hours after the solar wind driver, so a detection up to this long before the storm counts."""
    storms = storms.assign(start=storms.start - pd.Timedelta(hours=storm_lead_h))
    on_icme, on_storm = overlaps(detected, icmes), overlaps(detected, storms)
    shifted = detected[["start", "end"]] + pd.Timedelta(days=180)        # right detections, wrong time: matches by chance
    return {
        "intervals": len(detected),
        "icme_recall": on_icme.any(axis=0).mean(),
        "icme_recall_by_chance": overlaps(shifted, icmes).any(axis=0).mean(),
        "storm_recall": on_storm.any(axis=0).mean(),
        "intense_storm_recall": on_storm[:, storms.dst_min < -100].any(axis=0).mean(),
        "on_icme_or_storm": (on_icme.any(axis=1) | on_storm.any(axis=1)).mean(),   # detections explained by either list
    }


if __name__ == "__main__":
    iv = lambda pairs: pd.DataFrame({"start": pd.to_datetime([p[0] for p in pairs]), "end": pd.to_datetime([p[1] for p in pairs])})
    det = iv([("2020-01-01 00:00", "2020-01-01 05:00"), ("2020-02-01 00:00", "2020-02-02 00:00")])
    ref = iv([("2020-01-01 04:00", "2020-01-01 09:00"), ("2020-03-01 00:00", "2020-03-02 00:00")])
    assert overlaps(det, ref).tolist() == [[True, False], [False, False]]
    dst = pd.Series([0, -60, -80, 0, -55, 0] + [0] * 20 + [-70.0], index=pd.date_range("2020", periods=27, freq="h"))
    s = storm_list(dst)
    assert len(s) == 2 and s.dst_min.tolist() == [-80, -70]   # 2 h gap merged, 21 h gap not
    storm = iv([("2020-06-02 00:00", "2020-06-02 06:00")]).assign(dst_min=-160)
    early = iv([("2020-06-01 19:00", "2020-06-01 19:00"), ("2020-06-01 04:00", "2020-06-01 04:00")])   # 5 h and 20 h before
    assert evaluate(early[:1], ref, storm)["storm_recall"] == 1 and evaluate(early[1:], ref, storm)["storm_recall"] == 0
    print("self-check ok")
