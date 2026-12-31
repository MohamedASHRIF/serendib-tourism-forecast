"""Shared chronological validation for the two-month tourism forecast."""

from collections import defaultdict

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error

from arrival_data import DATA, read_table, save_csv
from build_features import FEATURES, HORIZON, OFFSET, shift_month

TEST_START = "2026-01"
CUTOFF = shift_month(TEST_START, -HORIZON)
FOLD_STARTS = ("2024-08", "2024-12", "2025-04", "2025-08")
FOLD_MONTHS = 4
WEIGHTS = (0.5, 1.0)
SEED = 42


def development_rows(table):
    """Keep only outcomes available at the first test forecast date."""
    rows = [r for r in table if r["target_month"] <= CUTOFF]
    groups = defaultdict(set)
    for row in rows:
        month, market = row["target_month"], row["market"]
        if row["as_of"] != shift_month(month, -HORIZON):
            raise ValueError(f"Wrong observation date for {month}.")
        if market in groups[month]:
            raise ValueError(f"Duplicate market in {month}: {market}")
        groups[month].add(market)

    months = sorted(groups)
    if not months or months[0] != "2023-05" or months[-1] != CUTOFF:
        raise ValueError("Rebuild the feature table. Development months are incomplete.")
    names = groups[months[0]]
    for i, month in enumerate(months):
        if month != shift_month(months[0], i) or len(names) != 51 or groups[month] != names:
            raise ValueError(f"Missing or inconsistent market coverage near {month}.")
    return sorted(rows, key=lambda r: r["target_month"])


def split_by_time(rows, start):
    """All markets for a target month stay on the same side of each split."""
    end = shift_month(start, FOLD_MONTHS - 1)
    if end > CUTOFF:
        raise ValueError("Validation cannot extend past the development cutoff.")
    limit = shift_month(start, -HORIZON)
    train = [r for r in rows if r["target_month"] <= limit]
    valid = [r for r in rows if start <= r["target_month"] <= end]
    if not train or len(valid) != FOLD_MONTHS * 51:
        raise ValueError(f"Incomplete split starting {start}.")
    if max(r["target_month"] for r in train) > min(r["as_of"] for r in valid):
        raise ValueError("Training includes outcomes unavailable at forecast time.")
    return train, valid


def column(rows, name):
    return np.array([float(r[name]) for r in rows])


def inputs(rows):
    """Use the 18 named predictors. Identifiers, actuals and baselines stay out."""
    x = np.array([[float(r[key]) for key in FEATURES] for r in rows])
    if not np.isfinite(x).all():
        raise ValueError("Non-finite value in the model inputs.")
    return x


def feature_frame(rows):
    """Return named predictors for validation and forecasting."""
    return pd.DataFrame(inputs(rows), columns=FEATURES)


def response(rows):
    # Fit the signed log difference from the seasonal starting estimate.
    return np.log((column(rows, "actual") + OFFSET) / (column(rows, "anchor") + OFFSET))


def to_counts(rows, adjustment, weight):
    anchor = column(rows, "anchor")
    forecast = (anchor + OFFSET) * np.exp(weight * np.asarray(adjustment)) - OFFSET
    return np.maximum(forecast, 0.0)


def score(actual, predicted):
    """Errors in arrivals, plus two percentage errors and the R-squared score."""
    y = np.asarray(actual, dtype=float)
    p = np.asarray(predicted, dtype=float)
    if y.ndim != 1 or y.shape != p.shape or y.size < 2:
        raise ValueError("Provide matching one-dimensional observations and predictions.")
    if not (np.isfinite(y).all() and np.isfinite(p).all()) or (y < 0).any() or (p < 0).any():
        raise ValueError("Arrival counts must be finite and nonnegative.")
    if y.sum() == 0:
        raise ValueError("WAPE is undefined when total arrivals are zero.")
    errors = np.abs(p - y)
    ratios = np.divide(errors, y + p, out=np.zeros_like(y), where=(y + p) != 0)
    return dict(MAE=mean_absolute_error(y, p),
                RMSE=root_mean_squared_error(y, p),
                WAPE=100 * errors.sum() / y.sum(),
                sMAPE=200 * ratios.mean(),
                R2=r2_score(y, p),
                Bias=(p - y).mean())


def fold_predictions(train, valid, learners, rules):
    """Fit each candidate inside its fold, then try both correction weights."""
    predictions = {}
    for name, key in rules.items():
        predictions[name, "rule", 0.0] = column(valid, key)
    x_train = feature_frame(train)
    x_valid = feature_frame(valid)
    target = response(train)
    for name, settings, estimator in learners:
        # A fresh pipeline ensures the scaler also sees training data only.
        model = clone(estimator).fit(x_train, target)
        adjustment = model.predict(x_valid)
        for weight in WEIGHTS:
            predictions[name, settings, weight] = to_counts(valid, adjustment, weight)
    return predictions


def evaluate(learners, rules, output):
    """Pool the four periods and retain the lowest-MAE setting of each method."""
    rows = development_rows(read_table(DATA / "model_table.csv"))
    validation, fold_scores = [], []
    all_predictions = defaultdict(list)
    for start in FOLD_STARTS:
        train, valid = split_by_time(rows, start)
        validation.extend(valid)
        actual = column(valid, "actual")
        for key, estimates in fold_predictions(train, valid, learners, rules).items():
            name, settings, weight = key
            all_predictions[key].extend(estimates)
            fold_scores.append(dict(start=start, end=valid[-1]["target_month"],
                                    train_end=train[-1]["target_month"], train_n=len(train),
                                    valid_n=len(valid), method=name, settings=settings,
                                    weight=weight, **score(actual, estimates)))

    actual = column(validation, "actual")
    candidates = []
    for (name, settings, weight), estimates in all_predictions.items():
        candidates.append(dict(method=name, settings=settings, weight=weight,
                               n=len(validation), **score(actual, estimates)))
    candidates.sort(key=lambda r: (r["MAE"], r["method"], r["settings"], r["weight"]))
    best = {}
    for row in candidates:
        best.setdefault(row["method"], row)

    predictions = []
    for i, row in enumerate(validation):
        result = {k: row[k] for k in ("target_month", "as_of", "market", "actual")}
        for method, spec in best.items():
            result[method] = float(all_predictions[method, spec["settings"], spec["weight"]][i])
        predictions.append(result)

    save_csv(output / "metrics.csv", list(best.values()))
    save_csv(output / "candidates.csv", candidates)
    save_csv(output / "folds.csv", fold_scores)
    save_csv(output / "predictions.csv", predictions)
    return list(best.values())
