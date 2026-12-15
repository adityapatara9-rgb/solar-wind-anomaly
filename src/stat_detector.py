"""Statistical detector.

level anomaly : value far from its baseline (robust z-score), e.g. inside an ICME
jump anomaly  : V, Np and B all jump UP in the same hour, i.e. a shock
"""
import numpy as np
import pandas as pd

MAD_TO_SIGMA = 1.4826                 # MAD * 1.4826 = sigma of a normal distribution
K = 3.0                               # final threshold: recall first, see results/threshold_sensitivity.csv
LEVEL_PARAMS = ["V", "Np", "Tp", "B", "Bz"]
JUMP_PARAMS = ["V", "Np", "B"]
LOG_PARAMS = ["Np", "Tp", "B"]


def robust_z(x, window=None, center=True, ref=None):
    """window=None: one baseline for all years, taken from ref (default: x itself). window='27D': one solar rotation around each hour."""
    if window is None:
        ref = x if ref is None else ref
        med = ref.median()
        mad = (ref - med).abs().median()
    else:
        roll = lambda s: s.rolling(window, center=center, min_periods=24 * 7).median()
        med = roll(x)
        mad = roll((x - med).abs())  # shortcut: approximates the true rolling MAD; fine for hourly data, exact needs a per-window loop
    return (x - med) / (MAD_TO_SIGMA * mad)


def iqr_score(x):
    """Tukey-fence score: how many IQRs beyond Q1/Q3 (0 inside the box). Flag at 1.5 (outlier) or 3 (far out)."""
    q1, q3 = x.quantile([0.25, 0.75])
    iqr = q3 - q1
    return ((x - q3).clip(lower=0) + (q1 - x).clip(lower=0)) / iqr


def log_params(df):
    t = df[LEVEL_PARAMS].copy()
    t[LOG_PARAMS] = np.log10(t[LOG_PARAMS])
    return t


def detect(df, k=K, window=None, center=True, method="mad", ref=None):
    """method='mad': robust z (window used). method='iqr': global Tukey fences, k = fence multiplier.
    ref: take the global baseline from this DataFrame instead of df (to test on years the baseline has not seen)."""
    t = log_params(df)
    r = t if ref is None else log_params(ref)
    if method == "iqr":
        z = pd.DataFrame({p: iqr_score(t[p]) for p in LEVEL_PARAMS})
    else:
        z = pd.DataFrame({p: robust_z(t[p], window, center, r[p]) for p in LEVEL_PARAMS})
    zj = pd.DataFrame({p: robust_z(t[p].diff(), ref=r[p].diff()) for p in JUMP_PARAMS})  # hourly change has no solar-cycle drift
    out = pd.DataFrame({
        "level_flag": (z.abs() > k).any(axis=1),
        # "any one param jumps" flagged 12-16 % of hours: hourly Np/B noise is heavy-tailed
        "jump_flag": (zj > (k if method == "mad" else 3.5)).all(axis=1),  # IQR runs keep the MAD shock rule, so only the level method differs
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
    assert iqr_score(pd.Series([0, 1, 2, 3, 4, 10.0])).round(2).tolist() == [0.5, 0.1, 0, 0, 0.1, 2.5]  # Q1=1.25, Q3=3.75, IQR=2.5
    print("self-check ok")
