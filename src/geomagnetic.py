"""Do anomalous intervals line up with geomagnetic storms more often than chance?"""
import numpy as np
import pandas as pd

LAG_H = 12     # Dst reacts hours after the solar wind, so look until 12 h after the interval ends


def add_min_dst(iv, dst, lag_h=LAG_H):
    """Lowest Dst from the start of each interval to lag_h hours after its end.
    The window stops where the next interval starts, so that its storm is not counted twice."""
    to_next = (iv.start.shift(-1) - iv.start) / pd.Timedelta("1h")
    hours = (iv.duration_h + lag_h).clip(upper=to_next.fillna(np.inf)).astype(int)
    first = dst.index.get_indexer(iv.start)
    return iv.assign(dst_window_h=hours, min_dst=[dst.iloc[i:i + n].min() for i, n in zip(first, hours)])


def storm_share(starts, lengths, is_storm_hour):
    """Share of intervals that contain at least one storm hour (positions in hours, wrapping round the end of the data)."""
    n = len(is_storm_hour)
    total = np.concatenate([[0], np.cumsum(np.tile(is_storm_hour, 2))])
    s = starts % n
    return (total[s + lengths] - total[s] > 0).mean()


def compare_with_chance(iv, dst, threshold=-50, n_shifts=1000, seed=0):
    """iv comes from add_min_dst. Move all intervals together by a random time, n_shifts times: the matches that remain are chance (null test)."""
    starts = dst.index.get_indexer(iv.start)
    lengths = iv.dst_window_h.to_numpy()
    storm = (dst < threshold).to_numpy()
    month = 24 * 30
    shifts = np.random.default_rng(seed).integers(month, len(dst) - month, n_shifts)
    chance = np.array([storm_share(starts + k, lengths, storm) for k in shifts])
    real = storm_share(starts, lengths, storm)
    return {"share_with_storm": real, "share_by_chance": chance.mean(), "lift": real / chance.mean(),
            "p_value": ((chance >= real).sum() + 1) / (n_shifts + 1)}


if __name__ == "__main__":
    dst = pd.Series(0.0, index=pd.date_range("2020", periods=24 * 365, freq="h"))
    dst.iloc[[1010, 5000]] = -80
    iv = pd.DataFrame({"start": dst.index[[1000, 3000]], "end": dst.index[[1002, 3002]], "duration_h": 3})
    assert add_min_dst(iv, dst).min_dst.tolist() == [-80, 0]        # storm 8 h after the first interval ends
    close = pd.DataFrame({"start": dst.index[[1000, 1006]], "end": dst.index[[1002, 1008]], "duration_h": 3})
    assert add_min_dst(close, dst).min_dst.tolist() == [0, -80]     # the storm belongs to the second interval only
    r = compare_with_chance(add_min_dst(iv, dst), dst)
    assert r["share_with_storm"] == 0.5 and r["share_by_chance"] < 0.02
    print("self-check ok")
