"""Statistical checks on the processed LSOA table.

These checks sit alongside the original pipeline. They do not change any
reported result: they re-read the processed Parquet output and report what the
reported numbers look like once spatial dependence, outliers and the missing
Greater Manchester data are taken into account.

Run (needs data/processed from spark_pipeline.py):

    python src/stats_checks.py --parquet-dir data/processed/lsoa_crime_deprivation
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.model_selection import GroupKFold
from sklearn.neighbors import NearestNeighbors

from config import load_settings, repo_path
from estimate_gm_crime_rate import GM_BOROUGHS
from train_model import FEATURE_COLUMNS, add_hotspot_label, build_models

RNG_SEED = 42


def holm_adjust(p_values: list[float]) -> list[float]:
    """Holm step-down adjustment. Returns adjusted p-values in input order."""
    m = len(p_values)
    order = np.argsort(p_values)
    adjusted = np.empty(m)
    running = 0.0
    for rank, idx in enumerate(order):
        value = (m - rank) * p_values[idx]
        running = max(running, value)
        adjusted[idx] = min(1.0, running)
    return adjusted.tolist()


def knn_weights(lon: np.ndarray, lat: np.ndarray, k: int = 8) -> np.ndarray:
    """Indices of the k nearest neighbours for each point (self excluded).

    Plain lon/lat distance is a rough approximation at English latitudes. It is
    adequate for a neighbourhood definition, not for distances.
    """
    coords = np.column_stack([lon, lat])
    nn = NearestNeighbors(n_neighbors=k + 1).fit(coords)
    _, idx = nn.kneighbors(coords)
    return idx[:, 1:]


def morans_i(values: np.ndarray, neighbours: np.ndarray) -> float:
    """Moran's I with row-standardised k-nearest-neighbour weights."""
    z = values - values.mean()
    denom = float((z ** 2).sum())
    if denom == 0:
        return 0.0
    k = neighbours.shape[1]
    lag = z[neighbours].mean(axis=1)
    return float((z * lag).sum() / denom) if k else 0.0


def morans_i_permutation(values: np.ndarray, neighbours: np.ndarray, n_perm: int = 199) -> dict[str, float]:
    rng = np.random.default_rng(RNG_SEED)
    observed = morans_i(values, neighbours)
    perm = np.array([morans_i(rng.permutation(values), neighbours) for _ in range(n_perm)])
    p_value = float((1 + (np.abs(perm) >= abs(observed)).sum()) / (n_perm + 1))
    return {"morans_i": observed, "p_value_permutation": p_value, "n_perm": n_perm}


def bootstrap_ci(values_a: np.ndarray, values_b: np.ndarray, fn, n_boot: int = 500) -> tuple[float, float, float]:
    rng = np.random.default_rng(RNG_SEED)
    point = float(fn(values_a, values_b))
    draws = []
    for _ in range(n_boot):
        a = rng.choice(values_a, size=len(values_a), replace=True)
        b = rng.choice(values_b, size=len(values_b), replace=True)
        draws.append(fn(a, b))
    low, high = np.percentile(draws, [2.5, 97.5])
    return point, float(low), float(high)


def cohens_d(a: np.ndarray, b: np.ndarray) -> float:
    pooled = np.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
    return float((a.mean() - b.mean()) / pooled)


def decile_effects(data: pd.DataFrame) -> dict[str, object]:
    """Effect sizes for the deprivation gradient. Decile 1 is most deprived."""
    d1 = data.loc[data["imd_decile"] == 1, "crime_rate_per_1000"].to_numpy()
    d10 = data.loc[data["imd_decile"] == 10, "crime_rate_per_1000"].to_numpy()
    mean_ratio = bootstrap_ci(d1, d10, lambda a, b: a.mean() / b.mean())
    median_ratio = bootstrap_ci(d1, d10, lambda a, b: np.median(a) / np.median(b))
    d_log = cohens_d(np.log1p(d1), np.log1p(d10))
    rho, rho_p = stats.spearmanr(data["imd_score"], data["crime_rate_per_1000"])

    adjacent = []
    for lo in range(1, 10):
        a = data.loc[data["imd_decile"] == lo, "crime_rate_per_1000"]
        b = data.loc[data["imd_decile"] == lo + 1, "crime_rate_per_1000"]
        adjacent.append(stats.mannwhitneyu(a, b, alternative="greater").pvalue)
    return {
        "decile_means": data.groupby("imd_decile")["crime_rate_per_1000"].mean().round(1).to_dict(),
        "decile_medians": data.groupby("imd_decile")["crime_rate_per_1000"].median().round(1).to_dict(),
        "ratio_of_means_d1_d10": {"point": mean_ratio[0], "ci95": [mean_ratio[1], mean_ratio[2]]},
        "ratio_of_medians_d1_d10": {"point": median_ratio[0], "ci95": [median_ratio[1], median_ratio[2]]},
        "cohens_d_log1p_d1_vs_d10": d_log,
        "spearman_imd_score_vs_rate": {"rho": float(rho), "p": float(rho_p)},
        "adjacent_decile_mannwhitney_holm_p": holm_adjust(adjacent),
    }


def spatial_diagnostics(data: pd.DataFrame, k: int = 8) -> dict[str, object]:
    """Moran's I on the rate and on residuals of a rate ~ imd_score fit."""
    needed = ["avg_longitude", "avg_latitude", "imd_score", "crime_rate_per_1000"]
    frame = data.dropna(subset=needed)
    neighbours = knn_weights(frame["avg_longitude"].to_numpy(), frame["avg_latitude"].to_numpy(), k)
    rate = np.log1p(frame["crime_rate_per_1000"].to_numpy())
    slope, intercept = np.polyfit(frame["imd_score"].to_numpy(), rate, 1)
    residuals = rate - (slope * frame["imd_score"].to_numpy() + intercept)
    return {
        "k_neighbours": k,
        "n": int(len(frame)),
        "log_rate": morans_i_permutation(rate, neighbours),
        "residuals_of_log_rate_on_imd_score": morans_i_permutation(residuals, neighbours),
    }


def hotspot_cv(data: pd.DataFrame, group_col: str = "lad_name", n_splits: int = 5) -> dict[str, object]:
    """Hotspot models scored with whole local authorities held out.

    A random LSOA split lets neighbouring, similar LSOAs sit on both sides of
    the split. Holding out whole local authorities is a stricter test.
    """
    labelled, threshold = add_hotspot_label(data)
    labelled = labelled.dropna(subset=[group_col])
    x = labelled[FEATURE_COLUMNS].apply(pd.to_numeric, errors="coerce")
    y = labelled["hotspot"].to_numpy()
    groups = labelled[group_col].to_numpy()
    out: dict[str, object] = {"threshold": threshold, "n_splits": n_splits, "models": {}}
    for name, template in build_models().items():
        f1s, recalls, precisions = [], [], []
        for train_idx, test_idx in GroupKFold(n_splits=n_splits).split(x, y, groups):
            model = build_models()[name]
            model.fit(x.iloc[train_idx], y[train_idx])
            pred = model.predict(x.iloc[test_idx])
            tp = int(((pred == 1) & (y[test_idx] == 1)).sum())
            fp = int(((pred == 1) & (y[test_idx] == 0)).sum())
            fn = int(((pred == 0) & (y[test_idx] == 1)).sum())
            precision = tp / (tp + fp) if tp + fp else 0.0
            recall = tp / (tp + fn) if tp + fn else 0.0
            precisions.append(precision)
            recalls.append(recall)
            f1s.append(2 * precision * recall / (precision + recall) if precision + recall else 0.0)
        out["models"][name] = {
            "f1_mean": float(np.mean(f1s)), "f1_sd": float(np.std(f1s)),
            "precision_mean": float(np.mean(precisions)), "recall_mean": float(np.mean(recalls)),
        }
    return out


def run_all(parquet_dir: Path) -> dict[str, object]:
    data = pd.read_parquet(parquet_dir)
    data["crime_rate_per_1000"] = pd.to_numeric(data["crime_rate_per_1000"], errors="coerce")
    data["imd_decile"] = pd.to_numeric(data["imd_decile"], errors="coerce")
    data = data.dropna(subset=["crime_rate_per_1000", "imd_decile", "imd_score"])
    without_gm = data[~data["lad_name"].isin(GM_BOROUGHS)]
    return {
        "as_reported_including_gm": decile_effects(data),
        "excluding_greater_manchester": decile_effects(without_gm),
        "spatial_autocorrelation_excluding_gm": spatial_diagnostics(without_gm),
        "hotspot_random_split_reference": "see figures/hotspot_model_metrics.json",
        "hotspot_grouped_cv_including_gm": hotspot_cv(data),
        "hotspot_grouped_cv_excluding_gm": hotspot_cv(without_gm),
    }


def main() -> None:
    settings = load_settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parquet-dir", default=settings["processed_dir"])
    parser.add_argument("--out", default="figures/stats_checks.json")
    args = parser.parse_args()
    results = run_all(repo_path(args.parquet_dir))
    out = repo_path(args.out)
    out.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
