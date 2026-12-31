"""Validate three ensembles with the same rolling windows as the baselines."""

from catboost import CatBoostRegressor
from lightgbm import LGBMRegressor
from sklearn.ensemble import ExtraTreesRegressor

from arrival_data import RESULTS, read_table, save_csv
from compare_models import compare, draw_comparison, validate_reports
from evaluation import CUTOFF, SEED, evaluate

OUTPUT = RESULTS / "advanced"
BASELINES = RESULTS / "baselines"
REFERENCE_NAMES = {"Latest count", "Same month last year", "Seasonal blend",
                   "Ridge", "Random forest"}
ADVANCED_NAMES = {"Extra Trees", "CatBoost", "LightGBM"}


def advanced_models():
    """Return fresh estimators and the settings used to identify each one."""
    models = []
    for depth, leaf in ((7, 6), (12, 3)):
        model = ExtraTreesRegressor(
            n_estimators=180, max_features=0.85, max_depth=depth,
            min_samples_leaf=leaf, random_state=SEED, n_jobs=1,
        )
        models.append(("Extra Trees", f"depth={depth} leaf={leaf}", model))

    for depth, penalty in ((4, 6), (6, 4)):
        model = CatBoostRegressor(
            iterations=160, learning_rate=0.045, depth=depth, l2_leaf_reg=penalty,
            loss_function="RMSE", random_seed=SEED, thread_count=2,
            allow_writing_files=False, verbose=False,
        )
        models.append(("CatBoost", f"depth={depth} l2={penalty}", model))

    for leaves, child in ((7, 25), (15, 14)):
        model = LGBMRegressor(
            n_estimators=120, learning_rate=0.04, num_leaves=leaves,
            min_child_samples=child, reg_lambda=2.0, random_state=SEED,
            deterministic=True, force_col_wise=True, n_jobs=2, verbosity=-1,
        )
        models.append(("LightGBM", f"leaves={leaves} min_child={child}", model))
    return models


def main():
    if not all((BASELINES / name).is_file() for name in ("metrics.csv", "predictions.csv")):
        raise SystemExit("Baseline reports are missing. Run python train_baselines.py first.")

    baseline = read_table(BASELINES / "metrics.csv")
    reference = validate_reports(baseline, read_table(BASELINES / "predictions.csv"),
                                 REFERENCE_NAMES)
    print("Training Extra Trees, CatBoost and LightGBM on four validation windows...", flush=True)
    models = evaluate(advanced_models(), {}, OUTPUT)
    observed = validate_reports(models, read_table(OUTPUT / "predictions.csv"), ADVANCED_NAMES)
    if reference != observed:
        raise ValueError("Baseline and advanced observations differ. Rebuild the baseline reports.")

    ranked = compare(baseline, models)
    save_csv(OUTPUT / "comparison.csv", ranked)
    draw_comparison(ranked, OUTPUT / "comparison.png")

    print(f"Validation through {CUTOFF} | {len(observed)} market-months per method")
    print(f"{'Method':<22} {'MAE':>9} {'RMSE':>10} {'WAPE':>9} {'R2':>9}")
    for row in ranked:
        print(f"{row['method']:<22} {float(row['MAE']):>9.2f} {float(row['RMSE']):>10.2f} "
              f"{float(row['WAPE']):>8.2f}% {float(row['R2']):>9.4f}")
    print("Saved five CSV files and one chart in results/advanced/")
    print("2026 is reserved for final testing.")


if __name__ == "__main__":
    main()
