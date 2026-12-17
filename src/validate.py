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


def shifted_recall(detected, ref, index, shifts):
    """Share of the reference events that contain a detected hour after all detections move by k hours together (wrapping round the end of the data)."""
    n, hour = len(index), lambda t: ((t - index[0]) / pd.Timedelta("1h")).to_numpy()
    mask = np.zeros(n, int)
    for a, b in zip(hour(detected.start).astype(int), hour(detected.end).astype(int)):
        mask[a:b + 1] = 1
    total = np.concatenate([[0], np.cumsum(np.tile(mask, 3))])
    first, last = np.ceil(hour(ref.start)).astype(int) + n, np.floor(hour(ref.end)).astype(int) + n
    return np.array([(total[last + 1 - k] - total[first - k] > 0).mean() for k in shifts])


def random_shifts(n, count=1000, seed=0, same_cycle=False):
    """At least a month away. same_cycle: at most a year, so that active years are compared with active years."""
    rng, month = np.random.default_rng(seed), 24 * 30
    return rng.integers(month, 8766, count) * rng.choice([-1, 1], count) if same_cycle else rng.integers(month, n - month, count)


def f1_csi(precision, recall):
    """F1 and critical success index from event-level precision and recall."""
    return 2 * precision * recall / (precision + recall), 1 / (1 / precision + 1 / recall - 1)


def skill(hit, false_alarm, miss, quiet):
    """True skill statistic and Heidke skill score of a yes/no table. 0 = no better than chance, 1 = perfect."""
    tss = hit / (hit + miss) - false_alarm / (false_alarm + quiet)
    heidke = 2 * (hit * quiet - false_alarm * miss) / ((hit + miss) * (miss + quiet) + (hit + false_alarm) * (false_alarm + quiet))
    return tss, heidke


def daily_skill(detected, dst, threshold=-50):
    """Every day is one yes/no question: did it have an event, and did Dst go below the threshold?
    'next day too' also counts the day after an event, because a storm can follow after midnight."""
    inside = pd.Series(False, dst.index)
    for a, b in zip(detected.start, detected.end):
        inside[a:b] = True
    said, storm = (x.groupby(x.index.floor("D")).any() for x in (inside, dst < threshold))
    table = lambda f: ((f & storm).sum(), (f & ~storm).sum(), (~f & storm).sum(), (~f & ~storm).sum())
    tss, heidke = skill(*table(said))
    return {"day_tss": tss, "day_heidke": heidke, "day_tss_next_day_too": skill(*table(said | said.shift(1, fill_value=False)))[0]}


def evaluate(detected, icmes, storms, index, storm_lead_h=12):
    """storm_lead_h: Dst responds hours after the solar wind driver, so a detection up to this long before the storm counts.
    recall = share of the reference events caught, precision = share of the detections that match one."""
    storms = storms.assign(start=storms.start - pd.Timedelta(hours=storm_lead_h))
    on_icme, on_storm = overlaps(detected, icmes), overlaps(detected, storms)
    chance = shifted_recall(detected, icmes, index, random_shifts(len(index)))          # right detections, wrong time
    return {
        "intervals": len(detected),
        "icme_recall": on_icme.any(axis=0).mean(),
        "icme_recall_by_chance": chance.mean(),
        "icme_chance_sd": chance.std(),
        "icme_chance_same_cycle": shifted_recall(detected, icmes, index, random_shifts(len(index), same_cycle=True)).mean(),
        "storm_recall": on_storm.any(axis=0).mean(),
        "intense_storm_recall": on_storm[:, storms.dst_min < -100].any(axis=0).mean(),
        "icme_precision": on_icme.any(axis=1).mean(),
        "storm_precision": on_storm.any(axis=1).mean(),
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
    year = pd.date_range("2020-01-01", "2020-12-31 23:00", freq="h")
    assert evaluate(early[:1], ref, storm, year)["storm_recall"] == 1 and evaluate(early[1:], ref, storm, year)["storm_recall"] == 0
    assert shifted_recall(det, ref, year, [0, 24 * 30, len(year)]).tolist() == [0.5, 0.5, 0.5]     # unmoved; February moves into March; once round = unmoved
    assert shifted_recall(det, ref, year, [12]).tolist() == [0]
    assert skill(10, 0, 0, 10) == (1, 1) and skill(5, 5, 5, 5) == (0, 0)
    print("self-check ok")
