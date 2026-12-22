"""Train the sandbox research forest and build its offline review study.

All labels are generated for software and academic demonstration. They are not
verified UPI fraud outcomes and must not be presented as real-world performance.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import train_test_split

try:
    from .review_capacity import evaluate_capacity
except ImportError:
    from review_capacity import evaluate_capacity


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "backend" / "models"
CSV_FIELDS = (
    "cohort", "day_no", "budget", "transactions", "fraud_cases", "reviews",
    "model_found", "amount_found", "overlap",
)


def generate_scenarios(n: int, seed: int):
    """Return six model inputs and noisy synthetic outcomes for one seeded batch."""
    rng = np.random.default_rng(seed)
    typical = rng.uniform(200, 20000, n)
    ratio = rng.lognormal(mean=0.45, sigma=1.2, size=n)
    amount = np.clip(typical * ratio, 1, 1_000_000)
    recent = rng.poisson(2.5, n).clip(0, 100)
    hour = rng.integers(0, 24, n)
    new_recipient = rng.binomial(1, 0.28, n)
    features = np.column_stack([
        amount, typical, recent, hour, new_recipient, amount / typical
    ])
    logit = (
        -3.8
        + 1.35 * (ratio > 5)
        + 1.0 * new_recipient
        + 0.95 * (recent >= 5)
        + 0.6 * (hour < 5)
        + 0.4 * (ratio > 2)
    )
    probability = 1 / (1 + np.exp(-logit))
    labels = rng.binomial(1, probability)
    return features, labels


def _downsample_curve(x_values, y_values, max_points: int = 121):
    if len(x_values) <= max_points:
        indices = np.arange(len(x_values))
    else:
        indices = np.linspace(0, len(x_values) - 1, max_points, dtype=int)
    return [
        [round(float(x_values[index]), 6), round(float(y_values[index]), 6)]
        for index in indices
    ]


def _write_capacity_csvs(report: dict):
    reports_dir = ROOT / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    for cohort in ("validation", "test"):
        rows = [row for row in report["days"] if row["cohort"] == cohort]
        if not rows:
            continue
        with (reports_dir / f"{cohort}_synthetic.csv").open(
            "w", newline="", encoding="utf-8"
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    features, labels = generate_scenarios(16_000, seed=20261029)
    x_train_val, x_test, y_train_val, y_test = train_test_split(
        features, labels, test_size=0.15, random_state=42, stratify=labels
    )
    x_train, x_validation, y_train, y_validation = train_test_split(
        x_train_val, y_train_val, test_size=(0.15 / 0.85),
        random_state=43, stratify=y_train_val
    )

    model = RandomForestClassifier(
        n_estimators=160, min_samples_leaf=12, max_depth=10,
        n_jobs=-1, random_state=42
    )
    model.fit(x_train, y_train)
    validation_scores = model.predict_proba(x_validation)[:, 1]
    val_precision, val_recall, candidate_thresholds = precision_recall_curve(
        y_validation, validation_scores
    )
    val_f1 = (
        2 * val_precision[:-1] * val_recall[:-1]
        / (val_precision[:-1] + val_recall[:-1] + 1e-12)
    )
    best_threshold_index = int(np.argmax(val_f1))
    threshold = float(candidate_thresholds[best_threshold_index])

    scores = model.predict_proba(x_test)[:, 1]
    predictions = (scores >= threshold).astype(int)
    false_positive_rate, true_positive_rate, _ = roc_curve(y_test, scores)
    pr_precision, pr_recall, _ = precision_recall_curve(y_test, scores)

    threshold_sweep = []
    for sweep_threshold in np.linspace(0.05, 0.95, 91):
        sweep_predictions = (validation_scores >= sweep_threshold).astype(int)
        threshold_sweep.append({
            "threshold": round(float(sweep_threshold), 2),
            "precision": float(precision_score(y_validation, sweep_predictions, zero_division=0)),
            "recall": float(recall_score(y_validation, sweep_predictions, zero_division=0)),
            "f1": float(f1_score(y_validation, sweep_predictions, zero_division=0)),
            "flagged_count": int(sweep_predictions.sum()),
        })

    capacity = evaluate_capacity(model, generate_scenarios, OUT)
    joblib.dump({
        "model": model,
        "features": [
            "amount", "typical_amount", "recent_count", "hour", "new_recipient",
            "amount_to_typical_ratio",
        ],
        "version": "sandbox-ml-v1",
    }, OUT / "sandbox_pipeline.joblib")

    metrics = {
        "review_capacity": capacity,
        "dataset": "Generated sandbox scenarios",
        "model": "Random Forest",
        "warning": (
            "These are metrics against generated labels, not verified UPI fraud outcomes. "
            "They demonstrate the evaluation pipeline only and do not establish real-world detection performance."
        ),
        "train_rows": int(len(x_train)),
        "validation_rows": int(len(x_validation)),
        "test_rows": int(len(x_test)),
        "fraud_prevalence": float(y_test.mean()),
        "majority_class_baseline_accuracy": float(max((y_test == 0).mean(), (y_test == 1).mean())),
        "accuracy": float(accuracy_score(y_test, predictions)),
        "precision": float(precision_score(y_test, predictions, zero_division=0)),
        "recall": float(recall_score(y_test, predictions, zero_division=0)),
        "f1": float(f1_score(y_test, predictions, zero_division=0)),
        "pr_auc": float(average_precision_score(y_test, scores)),
        "roc_auc": float(roc_auc_score(y_test, scores)),
        "confusion_matrix": confusion_matrix(y_test, predictions).tolist(),
        "roc_curve": _downsample_curve(false_positive_rate, true_positive_rate),
        "pr_curve": _downsample_curve(pr_recall[::-1], pr_precision[::-1]),
        "threshold_sweep": threshold_sweep,
        "threshold": threshold,
        "validation_f1_at_threshold": float(val_f1[best_threshold_index]),
        "split": "Stratified 70/15/15 train/validation/test split; random_state=42/43",
        "features": [
            "amount", "typical_amount", "recent_count", "hour", "new_recipient",
            "amount_to_typical_ratio",
        ],
    }
    (OUT / "sandbox_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    _write_capacity_csvs(capacity)
    print(
        f"Saved sandbox metrics, {len(capacity['days'])} review comparisons, and CSV exports. "
        f"Accuracy={metrics['accuracy']:.1%}; review-test positives found="
        f"{sum(row['model_found'] for row in capacity['days'] if row['cohort'] == 'test')}"
    )


if __name__ == "__main__":
    main()
