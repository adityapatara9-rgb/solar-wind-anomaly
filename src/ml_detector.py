"""Isolation Forest detector: unusual COMBINATIONS of solar wind parameters (unsupervised)."""
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from src.eda import expected_tp

SEEDS = (0, 1, 2, 3, 4)


def features(df):
    """Dst and V*Bz are left out on purpose: they would build the storm result into the detector."""
    return pd.DataFrame({
        "log_Np": np.log10(df.Np),
        "log_Tp": np.log10(df.Tp),
        "log_B": np.log10(df.B),
        "V": df.V,
        "Bz": df.Bz,
        "log_T_ratio": np.log10(df.Tp / expected_tp(df.V)),   # << 0 inside ICMEs (too cold for their speed)
        "log_beta": np.log10(df.beta.clip(lower=0.01)),
        "log_Pdyn": np.log10(df.Pdyn.clip(lower=0.01)),
        "dV_3h": df.V.diff(3),
        "Bz_std_6h": df.Bz.rolling(6).std(),
    })


def fit_forests(x):
    """One forest per seed, so we can check that the result does not depend on luck."""
    return [IsolationForest(n_estimators=200, max_samples=256, random_state=s, n_jobs=-1).fit(x.dropna()) for s in SEEDS]


def anomaly_scores(forests, x):
    """Higher = easier to isolate = more unusual. One column per seed; hours with a missing feature stay NaN."""
    ok = x.dropna()
    return pd.DataFrame({i: -f.score_samples(ok) for i, f in enumerate(forests)}, index=ok.index).reindex(x.index)


def threshold_for(score, n_hours):
    """Score cut that flags the n_hours most unusual hours."""
    return score.nlargest(n_hours).iloc[-1]


def flag_most_unusual(score, n_hours):
    return score >= threshold_for(score, n_hours)


if __name__ == "__main__":
    rng = np.random.default_rng(0)
    x = pd.DataFrame(rng.normal(0, 1, (2000, 3)), columns=list("abc"))
    x["b"] = x.a + rng.normal(0, 0.1, 2000)      # a and b normally move together
    x.iloc[10] = [6, -6, 6]                      # far away
    x.iloc[20, 0] = np.nan
    s = anomaly_scores(fit_forests(x), x).mean(axis=1)
    assert s.idxmax() == 10 and np.isnan(s[20])
    assert flag_most_unusual(s, 50).sum() == 50
    print("self-check ok")
