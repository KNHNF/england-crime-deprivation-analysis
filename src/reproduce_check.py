"""Check the reported numbers against the committed result files.

Works with no raw data. It recomputes every derived number that can be
recomputed from `figures/*.json` and the decile table in `docs/07_results.md`
and compares it with what the README and docs state.

Exit code 0 when all checks pass, 1 otherwise. A failing check is reported, the
reported figure is never edited.

    python src/reproduce_check.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DECILE_TABLE = {1: 540.3, 2: 431.2, 3: 389.4, 4: 330.6, 5: 275.5, 6: 233.6, 7: 215.3, 8: 191.0, 9: 156.4, 10: 112.9}


def load(name: str) -> dict:
    return json.loads((ROOT / "figures" / name).read_text(encoding="utf-8"))


def classifier_metrics(matrix: list[list[int]]) -> dict[str, float]:
    (tn, fp), (fn, tp) = matrix
    precision = tp / (tp + fp)
    recall = tp / (tp + fn)
    return {
        "accuracy": (tn + tp) / (tn + fp + fn + tp),
        "precision_hotspot": precision,
        "recall_hotspot": recall,
        "f1_hotspot": 2 * precision * recall / (precision + recall),
    }


def run_checks() -> list[tuple[str, bool, str]]:
    results: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str) -> None:
        results.append((name, bool(ok), detail))

    hot = load("hotspot_model_metrics.json")
    for model, stored in hot["models"].items():
        for key, value in classifier_metrics(stored["confusion_matrix"]).items():
            check(f"{model} {key} matches confusion matrix", abs(value - stored[key]) < 1e-9, f"{value:.4f} vs {stored[key]:.4f}")
    matrix = hot["models"]["logistic_regression"]["confusion_matrix"]
    total = sum(sum(row) for row in matrix)
    check("test set is 25 percent of rows_used", abs(total - 0.25 * hot["rows_used"]) <= 1, f"{total} vs {0.25 * hot['rows_used']:.1f}")
    check("hotspot base rate is 25 percent of test set", abs(sum(matrix[1]) / total - 0.25) < 0.001, f"{sum(matrix[1]) / total:.4f}")
    check("feature importances sum to 1", abs(sum(hot["feature_importance"].values()) - 1) < 1e-6, f"{sum(hot['feature_importance'].values()):.6f}")

    values = list(DECILE_TABLE.values())
    check("decile means fall at every step", all(a > b for a, b in zip(values, values[1:])), "monotonic")
    ratio = DECILE_TABLE[1] / DECILE_TABLE[10]
    check("decile 1 to decile 10 ratio is 4.8", abs(ratio - 4.8) < 0.05, f"{ratio:.3f}")

    gm = load("gm_crime_rate_estimate.json")
    multiple = gm["gm_predicted_mean_crime_rate_per_1000"] / gm["gm_actual_mean_crime_rate_per_1000"]
    check("GM regression multiple matches stored", abs(multiple - gm["gm_predicted_vs_actual_multiple"]) < 1e-6, f"{multiple:.1f}")
    boroughs = gm["nearest_neighbour_comparison"]["boroughs"]
    neighbour_mean = sum(b["neighbour_mean_crime_rate_per_1000"] for b in boroughs) / len(boroughs)
    actual_mean = sum(b["actual_crime_rate_per_1000"] for b in boroughs) / len(boroughs)
    check("nearest-neighbour mean is 362.6 (docs/16)", abs(neighbour_mean - 362.6) < 0.1, f"{neighbour_mean:.1f}")
    check("nearest-neighbour gap is about 212x (docs/16)", abs(neighbour_mean / actual_mean - 212) < 2, f"{neighbour_mean / actual_mean:.1f}")

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    check("README quotes the 4.8x decile gap", "4.8x" in readme, "")
    for name, text in [("README", readme)]:
        for match in re.finditer(r"about (\d+)x gap", text):
            check(f"{name} GM gap figure matches docs", int(match.group(1)) in (212, 275), f"README says {match.group(1)}x, docs say 212x and 275x")
    return results


def main() -> int:
    results = run_checks()
    failed = 0
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")
        failed += not ok
    print(f"{len(results) - failed} of {len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
