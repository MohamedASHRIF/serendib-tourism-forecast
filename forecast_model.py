"""Fit a correction model and use its saved state for a two-month forecast."""

import pickle

import numpy as np
from sklearn.base import clone

from arrival_data import MODELS
from build_features import FEATURES, HORIZON, OFFSET, features_for, shift_month
from evaluation import feature_frame, response, to_counts

FILES = {"evaluation": MODELS / "evaluation.pkl", "deployment": MODELS / "deployment.pkl"}


def fit_model(spec, estimator, train):
    """Keep the feature order and fitted settings alongside a fresh estimator."""
    model = clone(estimator).fit(feature_frame(train), response(train))
    return {
        "method": spec["method"], "settings": spec["settings"],
        "weight": float(spec["weight"]), "features": list(FEATURES),
        "horizon": HORIZON, "offset": OFFSET, "training_rows": len(train),
        "trained_through": max(r["target_month"] for r in train),
        "markets": sorted({r["market"] for r in train}), "model": model,
    }


def predict_counts(bundle, rows):
    """Return unrounded counts. Actual arrivals are never inputs to this function."""
    if any(r["as_of"] != shift_month(r["target_month"], -HORIZON)
           or r["as_of"] < bundle["trained_through"] for r in rows):
        raise ValueError("The fitted model or observation date is too late for this forecast.")
    adjustment = bundle["model"].predict(feature_frame(rows))
    estimates = to_counts(rows, adjustment, bundle["weight"])
    if not np.isfinite(estimates).all():
        raise ValueError("Model produced a non-finite estimate.")
    return estimates


def save_model(bundle, stage):
    path = FILES[stage]
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    with temporary.open("wb") as stream:
        pickle.dump(bundle, stream, protocol=5)
    temporary.replace(path)


def load_model(stage="deployment"):
    """Only load the trusted local file produced by final_evaluation.py."""
    with FILES[stage].open("rb") as stream:
        bundle = pickle.load(stream)
    if (bundle["features"] != FEATURES or bundle["horizon"] != HORIZON
            or bundle["offset"] != OFFSET):
        raise ValueError("The feature definition has changed. Refit the model.")
    return bundle


def forecast(bundle, panel):
    """Forecast the month two months beyond the last observation in a panel."""
    target = shift_month(max(panel), HORIZON)
    if max(panel) != bundle["trained_through"]:
        raise ValueError("The latest data month must match the fitted model.")
    if any(sorted(counts) != bundle["markets"] for counts in panel.values()):
        raise ValueError("The forecast and training market groups differ.")
    rows = features_for(panel, target)
    estimates = predict_counts(bundle, rows)
    result = []
    for r, estimate in zip(rows, estimates, strict=True):
        previous = r["seasonal"]
        change = 100 * (estimate / previous - 1) if previous else None
        result.append(dict(target_month=target, as_of=r["as_of"], market=r["market"],
                           forecast=float(estimate), same_month_last_year=previous,
                           change_pct=change))
    return sorted(result, key=lambda r: -r["forecast"])


def forecast_in_panel_order(bundle, panel):
    """Return raw forecasts in the same order as the latest panel row."""
    values = {r["market"]: r["forecast"] for r in forecast(bundle, panel)}
    return [values[name] for name in panel[max(panel)]]
