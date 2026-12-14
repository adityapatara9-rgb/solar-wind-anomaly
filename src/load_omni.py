"""Read the OMNIWeb hourly subset (.lst) into a DataFrame indexed by time."""
import pandas as pd

# column order from omni2_hourly.fmt; value = OMNI fill value meaning "missing"
COLUMNS = {
    "year": None, "doy": None, "hour": None,
    "B": 999.9,            # |B| average, nT
    "By": 999.9,           # GSM, nT
    "Bz": 999.9,           # GSM, nT
    "sigmaB": 999.9,       # RMS of field vector, nT
    "Tp": 9999999.0,       # proton temperature, K
    "Np": 999.9,           # proton density, cm^-3
    "V": 9999.0,           # flow speed, km/s
    "alpha_ratio": 9.999,  # Na/Np
    "Pdyn": 99.99,         # flow pressure, nPa
    "beta": 999.99,
    "Kp10": 99,            # Kp * 10
    "sunspot": 999,
    "Dst": 99999,          # nT
    "AE": 9999,            # nT
    "pflux10": 99999.99,   # proton flux > 10 MeV
}


def load_omni(path):
    df = pd.read_csv(path, sep=r"\s+", header=None, names=list(COLUMNS))
    for col, fill in COLUMNS.items():
        if fill is not None:
            df[col] = df[col].mask(df[col] >= fill)
    df.index = pd.to_datetime(df.year * 1000 + df.doy, format="%Y%j") + pd.to_timedelta(df.hour, unit="h")
    df.index.name = "time"
    return df.drop(columns=["year", "doy", "hour"])
