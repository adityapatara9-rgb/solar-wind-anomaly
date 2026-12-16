"""Physics model of the Dst index: O'Brien & McPherron (2000), J. Geophys. Res. 105, 7707.

Dst falls while southward field pushes energy in, and recovers by itself afterwards.
The constants are the published ones, nothing is fitted to our data. Observed Dst is never used.
"""
import numpy as np
import pandas as pd

E_MIN = 0.49          # mV/m; below this no energy gets in (published constant)


def electric_field(df):
    """V x southward Bz in mV/m: the energy supply. Zero when Bz points north."""
    return df.V * (-df.Bz).clip(lower=0) * 1e-3


def predict_dst(df, start=0.0):
    """Dst of each hour from the solar wind of the hours before it. NaN where the solar wind data is missing.
    start: ring current of the first hour, 0 = quiet."""
    e = electric_field(df)
    ring = np.zeros(len(df))                                  # Dst*, the ring current part
    ring[0] = start
    for i, x in enumerate(e.fillna(0).to_numpy()[:-1]):       # missing hours: no supply, only recovery
        supply = -4.4 * (x - E_MIN) if x > E_MIN else 0.0
        recovery_h = 2.40 * np.exp(9.74 / (4.69 + x))
        ring[i + 1] = ring[i] + supply - ring[i] / recovery_h
    dst = pd.Series(ring, df.index) + 7.26 * np.sqrt(df.Pdyn) - 11      # add the push of solar wind pressure
    return dst.where(e.shift(1).notna())


if __name__ == "__main__":
    t = pd.date_range("2020", periods=100, freq="h")
    df = pd.DataFrame({"V": 500.0, "Bz": 5.0, "Pdyn": (11 / 7.26) ** 2}, index=t)
    assert predict_dst(df).iloc[1:].abs().max() < 1e-9        # northward field: no storm
    df.loc[t[10]:t[15], "Bz"] = -20                           # 6 h of strong southward field
    p = predict_dst(df)
    assert p.idxmin() == t[16] and p.min() < -100             # deepest right after the supply stops
    assert p.iloc[-1] > p.min() / 10                          # and it recovers
    print("self-check ok")
