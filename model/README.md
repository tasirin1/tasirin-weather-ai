# Model v1

Small L2 logistic regression (numpy only, no sklearn — not installed),
class-weighted balanced, trained by `scripts/train_model.py` on
`data/dataset-v1.csv` (115 rows: **6 rain / 109 dry**).
18 numeric features; missing values median-imputed; features
standardised. `vonis_pct` (the existing verdict) is deliberately not a
feature so it stays an honest comparator; `sim_pct` (physics
simulation) is a feature and is also reported standalone.

`model-v1.json` (3.8 KB) holds features, imputation medians, means,
stds, weights, bias and threshold — the Android app (minSdk 29) can
evaluate it with plain arithmetic:
`p = sigmoid(bias + sum(w_i * (impute(x_i)-mean_i)/std_i))`.

## Evaluation — leave-one-out CV (2026-12-11)

Imputation/standardisation recomputed inside each fold. Threshold 0.5.

| Predictor | n | Accuracy | Rain recall | Rain precision | Specificity | Balanced acc | AUC | Brier |
|---|---|---|---|---|---|---|---|---|
| **Model v1 (LOO)** | 115 | 0.861 | 0.500 (3/6) | 0.188 (3/16) | 0.881 | 0.690 | 0.616 | 0.1128 |
| Always dry (baseline) | 115 | **0.948** (109/115) | 0.000 | — | 1.000 | 0.500 | 0.500 | 0.0522 |
| Prevalence probability | 115 | 0.948 | 0.000 | — | 1.000 | 0.500 | 0.500 | **0.0495** |
| vonis_pct as probability | 114 | 0.395 | 0.500 (3/6) | 0.043 | 0.389 | 0.444 | 0.517 | 0.2736 |
| sim_pct as probability | 108 | 0.639 | 0.500 (3/6) | 0.077 | 0.647 | 0.574 | 0.578 | 0.2372 |

Confusion (model v1): TP 3, FP 13, FN 3, TN 96.

## Honest verdict: not ready to use

- Model v1 **loses to the always-dry baseline on accuracy**
  (0.861 vs 0.948) and its probabilities are worse calibrated than
  just predicting the base rate (Brier 0.1128 vs 0.0495). Class
  weighting inflates rain probabilities, which is expected with only
  6 positive examples.
- What it does show: some signal above chance — balanced accuracy
  0.690 and AUC 0.616, catching 3 of 6 rain observations at the cost
  of 13 false alarms. Better AUC than vonis_pct (0.517) and sim_pct
  (0.578) alone on this set, but with 6 positives every one of these
  numbers moves by ~17 points of recall per single observation.
- Largest weights (hour, mm_open_meteo, pop_weather_com, sim_pct)
  should not be read as causal; `hour` in particular likely just
  reflects that the few rain observations happened in the afternoon.
- vonis_pct/sim_pct at a 0.5 threshold look poor partly because they
  are window/verdict percentages, not calibrated hourly probabilities;
  their AUC is the fairer comparison.

## What would make v2 credible

- More rain observations (the binding constraint is 6 positives, not
  the algorithm). Dozens of rain labels minimum before trusting
  recall/precision.
- Probability calibration (e.g. Platt/isotonic) once positives allow.
- Per-location training from each user's own observations, as planned;
  this model is one location's history.
- Re-evaluate with time-based splits once the series is longer;
  LOO on adjacent hours is optimistic because neighbouring rows are
  correlated.

Do not ship model v1 as the app's verdict. It is a baseline artefact
proving the pipeline (dataset -> train -> tiny JSON -> LOO evaluation)
works end to end.
