# Advanced models for forecasting tourist arrivals

Extra Trees recorded the lowest validation mean absolute error (MAE) across the eight methods. Its average miss was **630.92 arrivals per market per month**, compared with 685.99 for Random Forest, the strongest baseline. This reduced MAE by 8.03%. The gap between Extra Trees and CatBoost was only 9.37 arrivals, so it is worth checking how they performed in different periods.

![Validation MAE for all eight methods](../results/advanced/comparison.png)

## How consistent was the result?

Each column uses the setting with the lowest pooled MAE for that method. Each period contains four target months and 51 groups, or 204 predictions.

| Validation period | Extra Trees | CatBoost | LightGBM | Random Forest |
| --- | ---: | ---: | ---: | ---: |
| Aug to Nov 2024 | 577.81 | 529.16 | 696.74 | 595.35 |
| Dec 2024 to Mar 2025 | 689.49 | 737.74 | 757.34 | 718.73 |
| Apr to Jul 2025 | 762.91 | 834.63 | 904.42 | 925.60 |
| Aug to Nov 2025 | 493.48 | 459.62 | 477.59 | 504.28 |
| All 816 predictions | 630.92 | 640.29 | 709.03 | 685.99 |

CatBoost had the smaller error in the first and last periods. Extra Trees did better in the middle two periods and had lower MAE than Random Forest in all four. This comparison selected Extra Trees before the [final evaluation](FINAL_EVALUATION.md). The comparison covers 16 distinct months and does not establish how the ranking will change in a later year.

## Experimental design

The same [18 predictors](../data/processed/FEATURES.md), market groups and [four time windows](BASELINES.md) are used for every learned model. The training cutoff precedes the first target of each window by two months. All 51 groups for a target month stay together. The first 2026 forecast could only use outcomes through November 2025, so the validation windows end there. **January to November 2026 was kept separate for the final test.**

Each model predicts how much to adjust a seasonal estimate. That estimate combines 80% of the count from the same month last year with 20% of the recent three-month mean. The fitted target is the log ratio of actual to estimated arrivals after adding 10 to both. Each model uses seed 42. The comparison tries half and full log adjustments with each pair of settings, giving 12 candidates. Ranking uses pooled MAE on unrounded counts.

| Method | Why it was included | Settings compared | Lowest validation MAE setting |
| --- | --- | --- | --- |
| Extra Trees | Averages trees built with randomized thresholds to model interactions between demand, calendar and growth. | 180 trees and 85% feature fraction. Depth and minimum leaf size of (7, 6) or (12, 3). | Depth 12, minimum leaf size 3, half adjustment |
| CatBoost | Builds successive trees to correct errors left by earlier trees. | 160 iterations at learning rate 0.045. Depth and L2 penalty of (4, 6) or (6, 4). | Depth 6, L2 penalty 4, half adjustment |
| LightGBM | Tests a different boosting strategy that expands individual leaves. | 120 iterations at learning rate 0.04. Maximum leaves and minimum child samples of (7, 25) or (15, 14). | 7 leaves, 25 minimum child samples, half adjustment |

## Review the evidence

[All eight methods](../results/advanced/comparison.csv) are ranked by MAE. The reduction column measures the percentage improvement relative to the lowest baseline MAE. Negative values mean higher error than that baseline. WAPE and sMAPE are percentages. Bias is predicted minus actual arrivals.

- [Three advanced methods](../results/advanced/metrics.csv) gives the leading setting and six metrics for each model.
- [Candidate scores](../results/advanced/candidates.csv) contains the 12 settings and weights.
- [Window scores](../results/advanced/folds.csv) contains all 48 candidate and period combinations.
- [Validation predictions](../results/advanced/predictions.csv) gives counts for the same 816 observations as the [baseline predictions](../results/baselines/predictions.csv).

The comparison script checks for duplicate keys, missing months and inconsistent reporting dates. It recalculates the scores from saved predictions and verifies identical market, month and actual count combinations before ranking.

## Reproduce

Use the project's Python environment from the repository root. Run the baseline script first if its results are missing or if the inputs have changed.

```powershell
python -m pip install -r requirements-eda.txt
python train_baselines.py
python train_advanced.py
python -m unittest discover -s tests -v
```

The [training script](../train_advanced.py) uses the [shared evaluation code](../evaluation.py). The [comparison script](../compare_models.py) creates the ranking and chart. Run the [tests](../tests/test_advanced.py) after training. The [evaluation script](../final_evaluation.py) uses these validation reports to select the model before scoring the test months.

## Sources and assistance

The [Sri Lanka Tourism Development Authority](https://www.sltda.gov.lk/en/tourist-arrivals-from-all-countries) provides the source data. Model documentation covers [Extra Trees](https://scikit-learn.org/1.8/modules/generated/sklearn.ensemble.ExtraTreesRegressor.html), [CatBoost](https://catboost.ai/docs/en/concepts/python-reference_catboostregressor) and [LightGBM](https://lightgbm.readthedocs.io/en/v4.6.0/pythonapi/lightgbm.LGBMRegressor.html). [pandas](https://pandas.pydata.org/docs/) keeps feature names attached to the model inputs. [Matplotlib](https://matplotlib.org/stable/) draws the chart. OpenAI ChatGPT assisted with coding, experiments, quality checks and documentation.
