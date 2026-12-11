#!/usr/bin/env python3
"""Train model v1: small L2 logistic regression (numpy only, no sklearn).

Data: data/dataset-v1.csv (115 rows, 6 rain / 109 dry at build time).
Class-weighted (balanced) because of the heavy imbalance. Evaluation is
leave-one-out cross-validation; imputation medians and standardisation
are recomputed inside each fold to avoid leakage. The existing verdict
(vonis_pct) is NOT a feature, so it stays an honest comparator; the
physics simulation (sim_pct) is a feature and also reported standalone.

Output: model/model-v1.json (features, medians, means, stds, weights,
bias, threshold, evaluation) — small enough to ship in the Android app
and evaluate with plain arithmetic. Also prints the evaluation table.
"""
import csv
import json
import math
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "dataset-v1.csv")
OUT = os.path.join(ROOT, "model", "model-v1.json")
L2 = 1.0  # predeclared, not tuned on the evaluation
THRESHOLD = 0.5

FEATURES = [
    "hour", "stale",
    "pop_weather_com", "pop_bmkg", "pop_meteoblue",
    "pop_weather_and_climate", "pop_open_meteo", "pop_ventusky",
    "pop_wttr", "pop_accuweather", "mm_open_meteo", "mm_yr_no",
    "sim_pct", "radar_echo", "aqi", "gust_kmh", "feels_c", "cape",
]


def load():
    rows = list(csv.DictReader(open(DATA)))
    X = np.full((len(rows), len(FEATURES)), np.nan)
    for i, r in enumerate(rows):
        for j, f in enumerate(FEATURES):
            v = r.get(f, "")
            if v not in ("", None):
                X[i, j] = float(v)
    y = np.array([int(r["rain"]) for r in rows])
    extra = {}
    for col in ("vonis_pct", "sim_pct"):
        extra[col] = np.array(
            [float(r[col]) if r.get(col) not in ("", None) else np.nan
             for r in rows])
    return X, y, extra


def prep(X_train, X_test):
    """Median-impute + standardise using train statistics only."""
    med = np.nanmedian(X_train, axis=0)
    med = np.where(np.isnan(med), 0.0, med)
    A = np.where(np.isnan(X_train), med, X_train)
    B = np.where(np.isnan(X_test), med, X_test)
    mu, sd = A.mean(axis=0), A.std(axis=0)
    sd = np.where(sd == 0, 1.0, sd)
    return (A - mu) / sd, (B - mu) / sd, med, mu, sd


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35, 35)))


def fit(X, y):
    """Class-weighted L2 logistic regression via IRLS/Newton."""
    n, d = X.shape
    n_pos = max(int(y.sum()), 1)
    n_neg = max(n - n_pos, 1)
    w_sample = np.where(y == 1, n / (2 * n_pos), n / (2 * n_neg))
    Xb = np.hstack([np.ones((n, 1)), X])
    beta = np.zeros(d + 1)
    pen = np.eye(d + 1) * L2
    pen[0, 0] = 0.0  # do not penalise bias
    for _ in range(100):
        p = sigmoid(Xb @ beta)
        W = w_sample * p * (1 - p) + 1e-9
        grad = Xb.T @ (w_sample * (p - y)) + pen @ beta
        hess = (Xb.T * W) @ Xb + pen
        step = np.linalg.solve(hess, grad)
        beta -= step
        if np.max(np.abs(step)) < 1e-10:
            break
    return beta  # [bias, weights...]


def metrics(y, prob, threshold=THRESHOLD):
    pred = (prob >= threshold).astype(int)
    tp = int(((pred == 1) & (y == 1)).sum())
    fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum())
    tn = int(((pred == 0) & (y == 0)).sum())
    # AUC by Mann-Whitney ranks (ties averaged)
    order = np.argsort(prob)
    ranks = np.empty(len(prob), float)
    ranks[order] = np.arange(1, len(prob) + 1)
    # average tied ranks
    srt = prob[order]
    i = 0
    while i < len(srt):
        j = i
        while j + 1 < len(srt) and srt[j + 1] == srt[i]:
            j += 1
        if j > i:
            ranks[order[i:j + 1]] = ranks[order[i:j + 1]].mean()
        i = j + 1
    n_pos, n_neg = int(y.sum()), int((1 - y).sum())
    auc = (ranks[y == 1].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg) \
        if n_pos and n_neg else float("nan")
    eps = 1e-15
    return {
        "n": int(len(y)), "rain": n_pos, "dry": n_neg,
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "accuracy": (tp + tn) / len(y),
        "recall_rain": tp / n_pos if n_pos else float("nan"),
        "precision_rain": tp / (tp + fp) if tp + fp else 0.0,
        "specificity": tn / n_neg if n_neg else float("nan"),
        "balanced_accuracy": 0.5 * ((tp / n_pos if n_pos else 0) +
                                    (tn / n_neg if n_neg else 0)),
        "auc": float(auc),
        "brier": float(np.mean((prob - y) ** 2)),
        "logloss": float(-np.mean(y * np.log(np.clip(prob, eps, 1)) +
                                   (1 - y) * np.log(np.clip(1 - prob, eps, 1)))),
    }


def main():
    X, y, extra = load()
    n = len(y)

    # Leave-one-out CV
    loo_prob = np.zeros(n)
    for i in range(n):
        mask = np.ones(n, bool)
        mask[i] = False
        Xtr, Xte, *_ = prep(X[mask], X[i:i + 1])
        beta = fit(Xtr, y[mask])
        loo_prob[i] = sigmoid(np.hstack([[1.0], Xte[0]]) @ beta)
    ev = {"model_v1_loo": metrics(y, loo_prob)}

    # Baselines / comparators
    ev["always_dry"] = metrics(y, np.zeros(n))
    ev["prevalence_prob"] = metrics(y, np.full(n, y.mean()))
    for col in ("vonis_pct", "sim_pct"):
        v = extra[col]
        ok = ~np.isnan(v)
        ev[col + "_as_prob"] = metrics(y[ok], v[ok] / 100.0)

    # Final model on all data
    Xall, _, med, mu, sd = prep(X, X)
    beta = fit(Xall, y)

    model = {
        "name": "tasirin-weather-ai model-v1",
        "type": "logistic_regression_l2_class_weighted",
        "trained_on": "data/dataset-v1.csv",
        "n_rows": n, "n_rain": int(y.sum()), "n_dry": int((1 - y).sum()),
        "features": FEATURES,
        "impute_median": [round(float(v), 6) for v in med],
        "mean": [round(float(v), 6) for v in mu],
        "std": [round(float(v), 6) for v in sd],
        "weights": [round(float(v), 6) for v in beta[1:]],
        "bias": round(float(beta[0]), 6),
        "threshold": THRESHOLD,
        "l2": L2,
        "inference": "p = sigmoid(bias + sum(w_i * (impute(x_i)-mean_i)/std_i))",
        "evaluation_loo": ev,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(model, f, indent=2)
        f.write("\n")

    print(f"rows={n} rain={int(y.sum())} dry={int((1-y).sum())}")
    for name, m in ev.items():
        print(f"{name:22s} n={m['n']:3d} acc={m['accuracy']:.3f} "
              f"recall={m['recall_rain']:.3f} prec={m['precision_rain']:.3f} "
              f"spec={m['specificity']:.3f} balacc={m['balanced_accuracy']:.3f} "
              f"auc={m['auc']:.3f} brier={m['brier']:.4f} "
              f"tp={m['tp']} fp={m['fp']} fn={m['fn']} tn={m['tn']}")
    print("weights:")
    for f, w in sorted(zip(FEATURES, beta[1:]), key=lambda t: -abs(t[1])):
        print(f"  {f:26s} {w:+.3f}")
    print(f"bias {beta[0]:+.3f} -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
