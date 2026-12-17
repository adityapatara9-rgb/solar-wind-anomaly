"""Why Isolation Forest? Same features, same number of flagged hours, four algorithms.

    python step4b_other_algorithms.py        (takes a few minutes)
"""
import pandas as pd
from sklearn.covariance import MinCovDet
from sklearn.neighbors import LocalOutlierFactor, NearestNeighbors
from sklearn.preprocessing import StandardScaler

from src.ml_detector import anomaly_scores, features, fit_forests, flag_most_unusual
from src.stat_detector import detect, to_intervals
from src.validate import evaluate, load_icmes, storm_list

df = pd.read_csv("data/processed/omni_hourly_clean.csv", index_col=0, parse_dates=True)
n = int(detect(df).anomaly.sum())
x = features(df).dropna()
z = StandardScaler().fit_transform(x)

# DBSCAN noise = not a core point and no core point within eps. Same result as sklearn's DBSCAN(min_samples=20),
# which would need every neighbour pair of 260k hours in memory.
dist, idx = NearestNeighbors(n_neighbors=20, n_jobs=-1).fit(z).kneighbors(z)


def dbscan_noise(eps):
    core = dist[:, -1] <= eps
    return ~core & ~((dist <= eps) & core[idx]).any(axis=1)


low, high = 0.1, 10.0
for _ in range(30):          # find the eps that flags n hours
    eps = (low + high) / 2
    low, high = (eps, high) if dbscan_noise(eps).sum() > n else (low, eps)

scores = {
    "isolation_forest": anomaly_scores(fit_forests(x), x).mean(axis=1),
    "mcd": pd.Series(MinCovDet(random_state=0).fit(x).mahalanobis(x), x.index),
    "lof_20_neighbours": pd.Series(-LocalOutlierFactor(n_neighbors=20, n_jobs=-1).fit(z).negative_outlier_factor_, x.index),
}
flags = {name: flag_most_unusual(s, n) for name, s in scores.items()}
flags |= {f"dbscan_eps_{e:.2f}": pd.Series(dbscan_noise(e), x.index) for e in (high, 0.8 * high, 0.9 * high, 1.1 * high, 1.2 * high)}

icmes, storms = load_icmes(df.index), storm_list(df.Dst)
rows = []
for name, f in flags.items():
    f = f.reindex(df.index, fill_value=False)
    rows.append({"algorithm": name, "flagged_%": f.mean() * 100, **evaluate(to_intervals(f), icmes, storms, df.index)})
table = pd.DataFrame(rows).round(3)
table.to_csv("results/algorithm_comparison.csv", index=False)
print(table.to_string(index=False))
