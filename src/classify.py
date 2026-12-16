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


def sir_checks(w, p):
    """w, p: data and physics from 1 day before the interval to 1 day after it."""
    if w.V.isna().all() or w.Np.isna().all() or p.pressure.isna().all():
        return [("Enough data", "no", "yes", False)]
    v_peak = w.V.idxmax()
    v_min = w.V[:v_peak].idxmin()
    rise = w.V.max() - w.V[v_min]
    density = w.Np[v_min:v_peak]
    lead = (v_peak - density.idxmax()) / pd.Timedelta("1h") if density.notna().any() else 0
    around = lambda t: w.Tp[t - pd.Timedelta("6h"):t + pd.Timedelta("6h")].median()
    heating = around(v_peak) / around(v_min)
    pile_up = p.pressure[v_min:v_peak].max() / p.pressure.median()
    return [("Speed rises", f"{rise:.0f} km/s", "at least 100 km/s", bool(rise >= 100)),
            ("Density peaks before speed", f"{lead:.0f} h before", "before", bool(lead > 0)),
            ("Plasma is heated", f"x {heating:.1f}", "more than x 1.5", bool(heating > 1.5)),
            ("Pressure piles up", f"x {pile_up:.1f}", "more than x 2", bool(pile_up > 2))]


def checks(start, end, df, phys):
    """Every rule of every type for one interval: {type: [(check, measured, needed, passed), ...]}, in order of priority."""
    w, p = df[start:end], phys[start:end]
    around = slice(start - DAY, end + DAY)
    cold = int(p.icme_like.sum())
    return {
        "ICME candidate": [("Hours with cold plasma and one more ICME sign", f"{cold} h", "at least 6 h", cold >= 6)],
        "SIR": sir_checks(df[around], phys[around]),
        "HSS": [("Fast wind (median speed)", f"{w.V.median():.0f} km/s", "at least 500 km/s", bool(w.V.median() >= 500)),
                ("Not cold (Tp / expected Tp)", f"{p.t_ratio.median():.2f}", "at least 0.5", bool(p.t_ratio.median() >= 0.5))],
    }


def classify(iv, df, icmes=None):
    """One label per interval, first match wins. Leave icmes out to test the rules without the catalogue."""
    phys = hourly_physics(df)
    in_catalogue = overlaps(iv, icmes).any(axis=1) if icmes is not None else np.zeros(len(iv), bool)
    kinds, shocks = [], []
    for s, e, known in zip(iv.start, iv.end, in_catalogue):
        passed = [kind for kind, rules in checks(s, e, df, phys).items() if all(r[3] for r in rules)]
        kinds.append("ICME" if known else (passed + ["Unclassified"])[0])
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
