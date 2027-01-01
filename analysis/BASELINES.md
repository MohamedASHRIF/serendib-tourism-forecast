# Forecasting baselines

How much does a learned correction improve on using the same month last year? These results use the [Serendib model table](../data/processed/model_table.csv). Each error compares a forecast with the observed Sri Lankan arrival count for a single source group in one month.

## Validation results

The lowest mean absolute error (MAE) came from Random Forest. Its error of 685.99 arrivals per group per month was 5.60% lower than the same-month rule at 726.70. The simple seasonal blend also outperformed Ridge on MAE.

| Method | MAE | RMSE | WAPE | R² |
| --- | ---: | ---: | ---: | ---: |
| Random Forest | 685.99 | 1,584.61 | 18.92% | 0.9484 |
| Seasonal blend | 720.23 | 1,756.02 | 19.86% | 0.9367 |
| Same month last year | 726.70 | 1,787.20 | 20.04% | 0.9344 |
| Ridge regression | 754.14 | 1,866.10 | 20.80% | 0.9285 |
| Latest observed count | 1,499.16 | 3,242.13 | 41.34% | 0.7841 |

Random Forest led overall, but it missed by an average of 925.60 arrivals from April to July 2025. The seasonal blend missed by 756.73 in those same months. Averages over the entire period can hide weaknesses in particular seasons.

## How the comparison works

Each training window starts in May 2023. The latest available label is two months before the first target in its validation window. All 51 groups in a month stay together. The fitted model stays fixed during the four months of each window. The inputs advance with the forecast month and always end two months earlier.

| Last training target | Training rows | Validation targets | Validation rows |
| --- | ---: | --- | ---: |
| June 2024 | 714 | August to November 2024 | 204 |
| October 2024 | 918 | December 2024 to March 2025 | 204 |
| February 2025 | 1,122 | April to July 2025 | 204 |
| June 2025 | 1,326 | August to November 2025 | 204 |

The four windows give 816 distinct validation observations. The script pools their predictions and selects the lowest MAE within each method. These scores help choose settings. The [January to November 2026 test](FINAL_EVALUATION.md) measures performance after model selection. December 2025 is excluded from fitting and validation because the January 2026 forecast can only use results through November 2025.

## Models and rules

- **Latest count** repeats the most recently available observation.
- **Same month last year** repeats the count from twelve months before the target.
- **Seasonal blend** gives 80% weight to the same month last year and 20% to the mean of the latest three observed months.
- **Ridge** uses all 18 inputs. Each training window fits its own standardization and regression. The search tried penalties of 3 and 100. The selected penalty was 100.
- **Random Forest** averages 180 trees with a feature fraction of 0.85 and seed 42. Depth 6 with a minimum of 10 observations per leaf gave lower MAE than depth 10 with 4 observations per leaf.

The two learned methods predict the correction ln((actual + 10) / (blend + 10)). For a correction z, the estimate is max(0, (blend + 10) × exp(weight × z) − 10). The offset keeps the logarithm defined for zeros. The search tried weights of 0.5 and 1.0 for each setting. Both models selected 0.5. The original blend stays fixed, so the learned models must improve on a meaningful starting estimate.

## Reading the reports

- [Metrics](../results/baselines/metrics.csv) compares each method using its chosen setting. MAE is the average absolute miss. RMSE gives greater weight to large misses. WAPE divides total absolute error by the total recorded arrivals. R² compares squared errors with variation around the observed mean.
- [Candidates](../results/baselines/candidates.csv) lists three rules and eight learned configurations. The weight column is zero for rules because they use no learned correction.
- [Window scores](../results/baselines/folds.csv) shows all 44 combinations of window and configuration. Positive bias indicates overprediction. Symmetric mean absolute percentage error uses a zero contribution when both actual and predicted counts are zero.
- [Predictions](../results/baselines/predictions.csv) lets you recalculate the metrics, inspect individual markets or plot the largest errors. Counts remain unrounded for scoring.

These are market-level results. The 816 rows cover only 16 distinct months and share national trends. A high pooled R² can reflect large differences in size between markets. It does not establish that individual market turning points are easy to forecast.

## Reproduce and review

From the project root, install the requirements and run the following commands after building the [features](../data/processed/FEATURES.md).

```powershell
python -m pip install -r requirements.txt
python train_baselines.py
python -m unittest discover -s tests -v
```

The implementation is in [evaluation.py](../evaluation.py) and [train_baselines.py](../train_baselines.py). The original counts are from [SLTDA](https://www.sltda.gov.lk/en/tourist-arrivals-from-all-countries). Method references include Hyndman and Athanasopoulos, [Forecasting: Principles and Practice, chapter 5](https://otexts.com/fpp3/toolbox.html), and scikit-learn's [Ridge](https://scikit-learn.org/1.8/modules/generated/sklearn.linear_model.Ridge.html) and [RandomForestRegressor](https://scikit-learn.org/1.8/modules/generated/sklearn.ensemble.RandomForestRegressor.html) documentation. The code also uses [NumPy](https://numpy.org/doc/), [SciPy](https://docs.scipy.org/doc/scipy/) and the [Python standard library](https://docs.python.org/3/library/). OpenAI ChatGPT assisted with the implementation, experiments, tests and documentation.
