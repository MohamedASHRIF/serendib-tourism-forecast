"""Compare three simple rules with Ridge regression and a random forest."""

from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from arrival_data import RESULTS
from evaluation import CUTOFF, SEED, evaluate

OUTPUT = RESULTS / "baselines"
RULES = {
    "Latest count": "latest",
    "Same month last year": "seasonal",
    "Seasonal blend": "anchor",
}


def baseline_models():
    models = []
    for alpha in (3, 100):
        pipeline = make_pipeline(StandardScaler(), Ridge(alpha=alpha))
        models.append(("Ridge", f"alpha={alpha}", pipeline))

    for depth, leaf in ((6, 10), (10, 4)):
        forest = RandomForestRegressor(n_estimators=180, max_features=0.85,
                                       max_depth=depth, min_samples_leaf=leaf,
                                       random_state=SEED, n_jobs=1)
        models.append(("Random forest", f"depth={depth} leaf={leaf}", forest))
    return models


def main():
    metrics = evaluate(baseline_models(), RULES, OUTPUT)
    print(f"Validation through {CUTOFF} | {metrics[0]['n']} market-months per method")
    print(f"{'Method':<22} {'MAE':>9} {'RMSE':>10} {'WAPE':>9} {'R2':>9}")
    for row in metrics:
        print(f"{row['method']:<22} {row['MAE']:>9.2f} {row['RMSE']:>10.2f} "
              f"{row['WAPE']:>8.2f}% {row['R2']:>9.4f}")
    print("Saved four CSV reports in results/baselines/")
    print("The January-November 2026 test period is reserved for final evaluation.")


if __name__ == "__main__":
    main()
