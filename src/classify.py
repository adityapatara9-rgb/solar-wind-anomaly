"""What kind of solar wind structure is each anomalous interval? Physics rules, thresholds from the literature.

ICME signatures : Richardson & Cane (1995), Zurbuchen & Richardson (2006)
SIR             : Jian et al. (2006) - speed rise, density peak before speed peak, pressure pile-up, heating
HSS             : V above 500 km/s (Grandin et al. 2019), not cold
shock           : fast-forward criteria of the Helsinki IPshocks database
"""
import numpy as np
import pandas as pd

from src.eda import expected_tp
from src.validate import overlaps

DAY = pd.Timedelta("24h")


def hourly_physics(df):
    out = pd.DataFrame(index=df.index)
    out["t_ratio"] = df.Tp / expected_tp(df.V)
    signs = pd.DataFrame({"low_beta": df.beta < 0.5,
                          "helium": df.alpha_ratio > 0.08,
                          "strong_smooth_B": (df.B > 8) & (df.sigmaB / df.B < 0.3)})
    # cold plasma is the primary ICME sign, but the dense wind near sector boundaries is cold too: ask for one more sign
    out["icme_like"] = (out.t_ratio < 0.5) & signs.any(axis=1)
    out["pressure"] = 3.98e-4 * df.B ** 2 * (1 + df.beta)     # magnetic + thermal, nPa
    # shortcut: hourly means smear a shock, so compare the hour before with the hour after; use 1-min data for exact times
    ratio = lambda c: df[c].shift(-1) / df[c].shift(1)
    out["shock_like"] = ((df.V.shift(-1) - df.V.shift(1) > 25) & (ratio("B") > 1.2) & (ratio("Np") > 1.2) & (ratio("Tp") > 1 / 1.2))
    return out


def is_sir(w, p):
    """w, p: data and physics from 1 day before the interval to 1 day after it."""
    if w.V.isna().all() or w.Np.isna().all() or p.pressure.isna().all():
        return False
    v_peak = w.V.idxmax()
    before = w[:v_peak]
    v_min = before.V.idxmin()
    rise = before[v_min:]
    if w.V.max() - before.V.min() < 100 or rise.Np.isna().all():
        return False
    np_peak = rise.Np.idxmax()
    heated = w.Tp[v_peak - pd.Timedelta("6h"):v_peak + pd.Timedelta("6h")].median() > 1.5 * w.Tp[v_min - pd.Timedelta("6h"):v_min + pd.Timedelta("6h")].median()
    piled_up = p.pressure[v_min:v_peak].max() > 2 * p.pressure.median()
    return bool(np_peak < v_peak and heated and piled_up)


def classify(iv, df, icmes=None):
    """One label per interval, first match wins. Leave icmes out to test the rules without the catalogue."""
    phys = hourly_physics(df)
    in_catalogue = overlaps(iv, icmes).any(axis=1) if icmes is not None else np.zeros(len(iv), bool)
    kinds, shocks = [], []
    for s, e, known in zip(iv.start, iv.end, in_catalogue):
        w, p = df[s:e], phys[s:e]
        around = slice(s - DAY, e + DAY)
        if known:
            kind = "ICME"
        elif p.icme_like.sum() >= 6:
            kind = "ICME candidate"
        elif is_sir(df[around], phys[around]):
            kind = "SIR"
        elif w.V.median() >= 500 and p.t_ratio.median() >= 0.5:
            kind = "HSS"
        else:
            kind = "Unclassified"
        kinds.append(kind)
        shocks.append(bool(phys.shock_like[s - pd.Timedelta("2h"):e].any()))
    return iv.assign(type=kinds, shock=shocks)


if __name__ == "__main__":
    t = pd.date_range("2020-01-01", periods=24 * 6, freq="h")
    quiet = pd.DataFrame({"V": 350.0, "Np": 5.0, "Tp": 3.5e4, "B": 5.0, "sigmaB": 2.0, "beta": 1.5, "alpha_ratio": 0.03}, index=t)
    iv = pd.DataFrame({"start": [t[60]], "end": [t[80]]})
    label = lambda d: classify(iv, d).type[0]
    assert label(quiet) == "Unclassified"
    cloud = quiet.copy()
    cloud.loc[t[60]:t[80], ["Tp", "B", "beta"]] = [8e3, 15, 0.1]           # cold, strong, magnetically dominated
    assert label(cloud) == "ICME candidate"
    hss = quiet.assign(V=600.0, Np=3.0, Tp=2e5)
    assert label(hss) == "HSS"
    sir = quiet.copy()
    sir.loc[t[60]:t[70], ["Np", "B"]] = [20, 12]                           # compression first ...
    sir.loc[t[60]:t[80], "V"] = np.linspace(350, 600, 21)
    sir.loc[t[70]:, "Tp"] = 2e5                                            # ... then fast hot wind
    sir.loc[t[81]:, "V"] = 590.0
    assert label(sir) == "SIR"
    shock = quiet.copy()
    shock.loc[t[70]:, ["V", "Np", "Tp", "B"]] = [450, 12, 1e5, 12]
    assert classify(iv, shock).shock[0] and not classify(iv, quiet).shock[0]
    print("self-check ok")
