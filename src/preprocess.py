"""Cleaning: impossible values -> NaN, interpolate gaps of <= 3 h, drop the empty proton-flux column."""
import pandas as pd

SW_COLS = ["B", "By", "Bz", "sigmaB", "Tp", "Np", "V", "alpha_ratio", "Pdyn", "beta"]
MAX_GAP_H = 3


def remove_impossible(df):
    """Extreme-but-possible values are kept on purpose: they are the anomalies we want."""
    bad = {
        "Np": df.Np <= 0,
        "Tp": df.Tp <= 0,
        "V": df.V <= 0,
        "B": df.B < 0,
        "Bz": df.Bz.abs() > df.B + 0.1,   # a component can't exceed the average magnitude
        "By": df.By.abs() > df.B + 0.1,
        "beta": df.beta < 0,
    }
    df = df.copy()
    for col, mask in bad.items():
        df.loc[mask, col] = float("nan")
    return df, {col: int(mask.sum()) for col, mask in bad.items()}


def fill_short_gaps(s, max_gap=MAX_GAP_H):
    """Interpolate only NaN runs of <= max_gap hours; longer gaps stay NaN."""
    isna = s.isna()
    run_len = isna.groupby((isna != isna.shift()).cumsum()).transform("size")
    short = isna & (run_len <= max_gap)
    return s.where(~short, s.interpolate(method="time", limit_area="inside")), short


def preprocess(df):
    df = df.drop(columns="pflux10")          # empty from mid-2020 onwards, patchy before 2006
    df["Kp"] = df.pop("Kp10") / 10
    df, impossible = remove_impossible(df)
    df["interpolated"] = False
    for col in SW_COLS:
        df[col], filled = fill_short_gaps(df[col])
        df["interpolated"] |= filled
    return df, impossible


if __name__ == "__main__":
    s = pd.Series([1, None, 3, None, None, None, None, 8.0], index=pd.date_range("2020", periods=8, freq="h"))
    out, _ = fill_short_gaps(s)
    assert out.iloc[1] == 2 and out.iloc[3:7].isna().all()   # 1 h gap filled, 4 h gap left alone
    print("self-check ok")
