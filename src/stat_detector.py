"""Statistical detector.

level anomaly : value far from its baseline (robust z-score), e.g. inside an ICME
jump anomaly  : V, Np and B all jump UP in the same hour, i.e. a shock
"""
import numpy as np
import pandas as pd

MAD_TO_SIGMA = 1.4826                 # MAD * 1.4826 = sigma of a normal distribution
LEVEL_PARAMS = ["V", "Np", "Tp", "B", "Bz"]
JUMP_PARAMS = ["V", "Np", "B"]
LOG_PARAMS = ["Np", "Tp", "B"]


def robust_z(x, window=None, center=True):
    """window=None: one baseline for all 11 years. window='27D': baseline = one solar rotation around each hour."""
    if window is None:
        med = x.median()
        mad = (x - med).abs().median()
    else:
        roll = lambda s: s.rolling(window, center=center, min_periods=24 * 7).median()
        med = roll(x)
        mad = roll((x - med).abs())  # shortcut: approximates the true rolling MAD; fine for hourly data, exact needs a per-window loop
    return (x - med) / (MAD_TO_SIGMA * mad)


def detect(df, k=3.5, window="27D", center=True):
    t = df[LEVEL_PARAMS].copy()
    t[LOG_PARAMS] = np.log10(t[LOG_PARAMS])
    z = pd.DataFrame({p: robust_z(t[p], window, center) for p in LEVEL_PARAMS})
    zj = pd.DataFrame({p: robust_z(t[p].diff()) for p in JUMP_PARAMS})  # hourly change has no solar-cycle drift
    out = pd.DataFrame({
        "level_flag": (z.abs() > k).any(axis=1),
        # "any one param jumps" flagged 12-16 % of hours: hourly Np/B noise is heavy-tailed
        "jump_flag": (zj > k).all(axis=1),
    })
    out["anomaly"] = out.level_flag | out.jump_flag
    return out.join(z.add_prefix("z_"))


def to_intervals(flag, max_gap=2, min_len=3):
    """Join flagged hours into intervals: bridge gaps <= max_gap h, drop intervals shorter than min_len h."""
    f = flag.astype(bool)
    run_len = f.groupby((f != f.shift()).cumsum()).transform("size")
    inside = f.cummax() & f[::-1].cummax()[::-1]
    f = f | (~f & (run_len <= max_gap) & inside)
    run = (f != f.shift()).cumsum()[f]
    iv = pd.DataFrame({"start": f[f].index.to_series().groupby(run).first(),
                       "end": f[f].index.to_series().groupby(run).last()})
    iv["duration_h"] = ((iv.end - iv.start) / pd.Timedelta("1h")).astype(int) + 1
    return iv[iv.duration_h >= min_len].reset_index(drop=True)


if __name__ == "__main__":
    idx = pd.date_range("2020-01-01", periods=24 * 60, freq="h")
    rng = np.random.default_rng(0)
    df = pd.DataFrame({p: 10 + rng.normal(0, 0.1, len(idx)) for p in LEVEL_PARAMS}, index=idx)
    df.loc["2020-01-20 10:00":"2020-01-20 15:00", "V"] = 30            # 6 h level anomaly in V only
    res = detect(df)
    iv = to_intervals(res.anomaly)
    assert len(iv) == 1 and iv.duration_h[0] == 6 and not res.jump_flag.any(), iv
    df.loc["2020-02-01":, JUMP_PARAMS] += 1                             # shock-like step in all three
    assert detect(df).jump_flag.sum() == 1
    flag = pd.Series([1, 1, 0, 0, 1, 1, 0, 0, 0, 1], index=idx[:10]).astype(bool)
    assert to_intervals(flag).duration_h.tolist() == [6]                 # 2 h gap bridged, lone hour dropped
    print("self-check ok")
