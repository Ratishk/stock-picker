from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


@dataclass
class SyntheticRecord:
    as_of: date
    features: dict[str, float]
    short_label: int
    long_label: int


@dataclass
class HistoricalModelRecord:
    as_of: date
    features: dict[str, float]
    short_label: int | None
    long_label: int | None
    short_return: float | None = None
    long_return: float | None = None
    meta: dict[str, Any] | None = None


def generate_synthetic_records(size: int = 240) -> list[SyntheticRecord]:
    rng = np.random.default_rng(7)
    records: list[SyntheticRecord] = []
    start = date(2023, 1, 1)
    for index in range(size):
        text_sentiment = rng.normal(0.0, 0.35)
        guidance_signal = rng.normal(0.0, 0.25)
        financial_quality = rng.normal(0.0, 0.4)
        valuation_score = rng.normal(0.0, 0.3)
        macro_alignment = rng.normal(0.0, 0.28)
        catalyst_intensity = rng.normal(0.0, 0.22)
        industry_score = rng.normal(0.0, 0.18)

        short_latent = (
            0.8 * text_sentiment
            + 0.65 * guidance_signal
            + 0.25 * catalyst_intensity
            + 0.18 * financial_quality
            + 0.15 * industry_score
            + 0.10 * macro_alignment
            + rng.normal(0.0, 0.3)
        )
        long_latent = (
            0.7 * financial_quality
            + 0.55 * valuation_score
            + 0.28 * macro_alignment
            + 0.24 * industry_score
            + 0.12 * text_sentiment
            + rng.normal(0.0, 0.3)
        )
        records.append(
            SyntheticRecord(
                as_of=start + timedelta(days=index),
                features={
                    "text_sentiment": text_sentiment,
                    "guidance_signal": guidance_signal,
                    "financial_quality": financial_quality,
                    "valuation_score": valuation_score,
                    "macro_alignment": macro_alignment,
                    "catalyst_intensity": catalyst_intensity,
                    "industry_score": industry_score,
                },
                short_label=int(short_latent > 0),
                long_label=int(long_latent > 0),
            )
        )
    return records


def _build_pipeline() -> Pipeline:
    return Pipeline(
        steps=[
            ("vectorizer", DictVectorizer(sparse=True)),
            ("scaler", StandardScaler(with_mean=False)),
            ("model", LogisticRegression(max_iter=500)),
        ]
    )


def _score_horizon(records: list[SyntheticRecord], label_name: str) -> dict[str, float]:
    x = [record.features for record in records]
    y = np.array([getattr(record, label_name) for record in records])
    splitter = TimeSeriesSplit(n_splits=5)
    metrics = {"accuracy": [], "precision": [], "recall": [], "roc_auc": []}
    for train_index, test_index in splitter.split(np.arange(len(x))):
        pipeline = _build_pipeline()
        x_train = [x[index] for index in train_index]
        x_test = [x[index] for index in test_index]
        pipeline.fit(x_train, y[train_index])
        preds = pipeline.predict(x_test)
        probs = pipeline.predict_proba(x_test)[:, 1]
        metrics["accuracy"].append(accuracy_score(y[test_index], preds))
        metrics["precision"].append(precision_score(y[test_index], preds, zero_division=0))
        metrics["recall"].append(recall_score(y[test_index], preds, zero_division=0))
        metrics["roc_auc"].append(roc_auc_score(y[test_index], probs))
    return {metric: round(float(np.mean(values)), 4) for metric, values in metrics.items()}


def run_demo_backtest() -> dict[str, object]:
    records = generate_synthetic_records()
    return {
        "sample_size": len(records),
        "short_term": _score_horizon(records, "short_label"),
        "long_term": _score_horizon(records, "long_label"),
        "feature_sets": ["text", "financials", "valuation", "macro", "catalysts", "industry"],
    }


def _safe_roc_auc(y_true: np.ndarray, probs: np.ndarray) -> float:
    if len(np.unique(y_true)) < 2:
        return 0.5
    return float(roc_auc_score(y_true, probs))

def _compute_metrics(y_true: np.ndarray, preds: np.ndarray, probs: np.ndarray) -> dict[str, float]:
    brier = float(np.mean((probs - y_true) ** 2)) if len(y_true) else 0.0
    return {
        "accuracy": float(accuracy_score(y_true, preds)),
        "precision": float(precision_score(y_true, preds, zero_division=0)),
        "recall": float(recall_score(y_true, preds, zero_division=0)),
        "roc_auc": float(_safe_roc_auc(y_true, probs)),
        "brier": brier,
    }

def _calibration_bins(y_true: np.ndarray, probs: np.ndarray, bins: int = 10) -> list[dict[str, float]]:
    if len(y_true) == 0:
        return []
    edges = np.linspace(0.0, 1.0, bins + 1)
    out: list[dict[str, float]] = []
    for idx in range(bins):
        lo = float(edges[idx])
        hi = float(edges[idx + 1])
        if idx == bins - 1:
            mask = (probs >= lo) & (probs <= hi)
        else:
            mask = (probs >= lo) & (probs < hi)
        if not np.any(mask):
            continue
        out.append(
            {
                "bin_low": lo,
                "bin_high": hi,
                "count": float(np.sum(mask)),
                "avg_prob": float(np.mean(probs[mask])),
                "empirical_rate": float(np.mean(y_true[mask])),
            }
        )
    return out


def _chronological_holdout_split(size: int) -> tuple[np.ndarray, np.ndarray] | None:
    if size < 12:
        return None
    holdout_size = max(5, int(round(size * 0.2)))
    holdout_size = min(holdout_size, size - 5)
    if holdout_size < 3:
        return None
    train_end = size - holdout_size
    train_index = np.arange(0, train_end)
    test_index = np.arange(train_end, size)
    return train_index, test_index

def _purged_time_series_splits(
    size: int,
    n_splits: int,
    purge: int,
    embargo: int,
) -> list[tuple[np.ndarray, np.ndarray]]:
    tscv = TimeSeriesSplit(n_splits=n_splits)
    splits: list[tuple[np.ndarray, np.ndarray]] = []
    for train_index, test_index in tscv.split(np.arange(size)):
        if len(test_index) == 0:
            continue
        test_start = int(test_index[0])
        test_end = int(test_index[-1])
        purge_start = max(0, test_start - purge)
        purge_end = min(size - 1, test_end + embargo)
        mask = (train_index < purge_start) | (train_index > purge_end)
        splits.append((train_index[mask], test_index))
    return splits


def _walk_forward_predictions(
    x: list[dict[str, float]],
    y: np.ndarray,
    start_index: int,
    max_points: int = 60,
) -> dict[str, object] | None:
    if start_index <= 6 or start_index >= len(x):
        return None
    points: list[dict[str, object]] = []
    end_index = min(len(x), start_index + max_points)
    for idx in range(start_index, end_index):
        train_index = np.arange(0, idx)
        if len(np.unique(y[train_index])) < 2:
            continue
        pipeline = _build_pipeline()
        pipeline.fit([x[i] for i in train_index], y[train_index])
        prob = float(pipeline.predict_proba([x[idx]])[0, 1])
        pred = int(prob >= 0.5)
        points.append({"index": int(idx), "prob": round(prob, 4), "pred": int(pred), "true": int(y[idx])})
    if len(points) < 5:
        return None
    probs = np.array([p["prob"] for p in points], dtype=float)
    preds = np.array([p["pred"] for p in points], dtype=int)
    y_true = np.array([p["true"] for p in points], dtype=int)
    metrics = _compute_metrics(y_true, preds, probs)
    return {
        "points": points[-30:],
        "metrics": {k: round(float(v), 4) for k, v in metrics.items()},
    }


def train_company_horizon(
    records: list[HistoricalModelRecord],
    label_name: str,
    current_features: dict[str, float],
    *,
    label_horizon_periods: int,
) -> dict[str, Any]:
    filtered = [record for record in records if getattr(record, label_name) is not None]
    if len(filtered) < 6:
        return {
            "enabled": False,
            "sample_size": len(filtered),
            "accuracy": None,
            "precision": None,
            "recall": None,
            "roc_auc": None,
            "probability": None,
            "top_drivers": [],
        }

    labels = np.array([getattr(record, label_name) for record in filtered], dtype=int)
    if len(np.unique(labels)) < 2:
        return {
            "enabled": False,
            "sample_size": len(filtered),
            "accuracy": None,
            "precision": None,
            "recall": None,
            "roc_auc": None,
            "probability": None,
            "top_drivers": [],
        }

    x = [record.features for record in filtered]
    n_splits = min(5, max(2, len(filtered) // 2))
    metrics = {"accuracy": [], "precision": [], "recall": [], "roc_auc": []}
    purge = max(1, int(label_horizon_periods))
    embargo = max(1, int(round(label_horizon_periods * 0.25)))
    splits = _purged_time_series_splits(len(x), n_splits=n_splits, purge=purge, embargo=embargo)
    for train_index, test_index in splits:
        if len(np.unique(labels[train_index])) < 2:
            continue
        pipeline = _build_pipeline()
        x_train = [x[index] for index in train_index]
        x_test = [x[index] for index in test_index]
        pipeline.fit(x_train, labels[train_index])
        preds = pipeline.predict(x_test)
        probs = pipeline.predict_proba(x_test)[:, 1]
        fold_metrics = _compute_metrics(labels[test_index], preds, probs)
        for key, value in fold_metrics.items():
            metrics.setdefault(key, []).append(value)

    holdout_metrics: dict[str, float] | None = None
    holdout_bins: list[dict[str, float]] | None = None
    walk_forward: dict[str, object] | None = None
    holdout_split = _chronological_holdout_split(len(x))
    if holdout_split is not None:
        train_index, test_index = holdout_split
        if len(np.unique(labels[train_index])) >= 2 and len(np.unique(labels[test_index])) >= 2:
            holdout_pipeline = _build_pipeline()
            x_train = [x[index] for index in train_index]
            x_test = [x[index] for index in test_index]
            holdout_pipeline.fit(x_train, labels[train_index])
            preds = holdout_pipeline.predict(x_test)
            probs = holdout_pipeline.predict_proba(x_test)[:, 1]
            holdout_metrics = _compute_metrics(labels[test_index], preds, probs)
            holdout_bins = _calibration_bins(labels[test_index], probs, bins=10)
            walk_forward = _walk_forward_predictions(x, labels, start_index=int(test_index[0]))

    final_pipeline = _build_pipeline()
    final_pipeline.fit(x, labels)
    probability = float(final_pipeline.predict_proba([current_features])[0, 1])
    model = final_pipeline.named_steps["model"]
    vectorizer = final_pipeline.named_steps["vectorizer"]
    feature_names = vectorizer.get_feature_names_out()
    top_drivers = []
    for index, feature_name in enumerate(feature_names):
        current_value = current_features.get(feature_name, 0.0)
        contribution = float(model.coef_[0][index] * current_value)
        if abs(contribution) < 1e-6:
            continue
        top_drivers.append(
            {
                "feature": feature_name,
                "direction": "positive" if contribution >= 0 else "negative",
                "impact_score": round(abs(contribution), 4),
                "value": round(current_value, 4),
            }
        )
    top_drivers.sort(key=lambda item: item["impact_score"], reverse=True)

    return {
        "enabled": True,
        "sample_size": len(filtered),
        "accuracy": round(float(np.mean(metrics["accuracy"])), 4) if metrics["accuracy"] else None,
        "precision": round(float(np.mean(metrics["precision"])), 4) if metrics["precision"] else None,
        "recall": round(float(np.mean(metrics["recall"])), 4) if metrics["recall"] else None,
        "roc_auc": round(float(np.mean(metrics["roc_auc"])), 4) if metrics["roc_auc"] else None,
        "cv": {
            "n_splits": int(n_splits),
            "purge": int(purge),
            "embargo": int(embargo),
            "accuracy": round(float(np.mean(metrics["accuracy"])), 4) if metrics["accuracy"] else None,
            "precision": round(float(np.mean(metrics["precision"])), 4) if metrics["precision"] else None,
            "recall": round(float(np.mean(metrics["recall"])), 4) if metrics["recall"] else None,
            "roc_auc": round(float(np.mean(metrics["roc_auc"])), 4) if metrics["roc_auc"] else None,
            "brier": round(float(np.mean(metrics["brier"])), 4) if metrics.get("brier") else None,
        },
        "holdout": None
        if holdout_metrics is None
        else {
            **{key: round(float(value), 4) for key, value in holdout_metrics.items()},
            "calibration_bins": holdout_bins or [],
            "walk_forward": walk_forward,
        },
        "probability": round(probability, 4),
        "top_drivers": top_drivers[:5],
    }
