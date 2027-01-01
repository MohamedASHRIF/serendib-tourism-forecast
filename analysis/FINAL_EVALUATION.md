# How well did the forecasts work in 2026?

For a tour operator planning two months ahead, the average Extra Trees forecast missed by **755 arrivals per market per month**. Using the same month of the previous year missed by 842. That is a 10.29% reduction in mean absolute error (MAE) across 561 forecasts. Results varied by market, so a national comparison alone would give an incomplete picture.

![Recorded and forecast national arrivals with signed monthly errors](../results/final/actual_vs_predicted.png)

## How the model was chosen

The [baseline](BASELINES.md) and [advanced model](ADVANCED_MODELS.md) experiments tested three rules and 20 combinations of model settings and correction weights. All 23 candidates used the same four chronological validation windows. Each covered four months and 51 market groups. Each learned model corrected a seasonal estimate using the [same 18 inputs](../data/processed/FEATURES.md).

The lowest pooled validation MAE decided the settings for each method. Among the three advanced methods, Extra Trees had the lowest MAE at 631.01 across 816 validation observations. It also ranked first across all eight methods. The selected settings were 180 trees, a maximum depth of 12, a minimum leaf size of 3, a feature fraction of 0.85 and a correction weight of 0.5. The script verifies and writes the [selection](../results/final/selection.csv) before reading the test data.

| Purpose | Target months | Examples |
| --- | --- | ---: |
| Fit for the historical test | May 2023 to November 2025 | 1,581 |
| Time gap | December 2025 | 51 |
| Evaluate all eight methods | January to November 2026 | 561 |
| Refit the selected method for future use | May 2023 to November 2026 | 2,193 |

The first test forecast targets January 2026. With a two-month horizon, November 2025 is the latest month available at that point. Each learner was fitted once for the test. Later forecasts used updated inputs through two months before their own target. For example, February could use December's observed count as an input. The fitted parameters stayed fixed. This is a historical simulation with monthly data from a single snapshot. Publication delays and later revisions could affect real forecasts.

## Test results

Each error below uses the original, unrounded market forecasts. [Full scores](../results/final/metrics.csv) include signed bias and symmetric mean absolute percentage error. The [individual forecasts](../results/final/test_predictions.csv) record the target month, last observed month and actual count for every market.

| Method | MAE | RMSE | WAPE | R² |
| --- | ---: | ---: | ---: | ---: |
| Ridge | 740.96 | 1,691.36 | 19.96% | 0.9560 |
| CatBoost | 752.69 | 1,671.18 | 20.27% | 0.9570 |
| Extra Trees | 754.97 | 1,631.56 | 20.33% | 0.9590 |
| LightGBM | 762.03 | 1,715.27 | 20.52% | 0.9547 |
| Random forest | 788.65 | 1,716.59 | 21.24% | 0.9546 |
| Same month last year | 841.58 | 1,975.16 | 22.67% | 0.9400 |
| Seasonal blend | 864.89 | 1,951.31 | 23.30% | 0.9414 |
| Latest count | 1,570.15 | 3,249.69 | 42.29% | 0.8375 |

Ridge had the lowest test MAE. Extra Trees had the lowest root mean squared error (RMSE), which gives more weight to large misses. Extra Trees remains the deployment choice because validation determined the model before testing. Switching to Ridge based on these scores would use the test set for model selection. The 561 market observations span only 11 months, with shared conditions across markets.

## Where did the model struggle?

- **Individual markets.** Extra Trees reduced MAE against the same-month rule in 24 of the 51 groups. Improvements in large markets explain part of the pooled result. India's MAE fell from 8,448 to 5,116, while the United Kingdom's rose from 2,718 to 3,468. See the [market breakdown](../results/final/by_market.csv) for the largest signed miss in each group.
- **National totals.** Summing group forecasts allows errors in opposite directions to cancel. Weighted absolute percentage error (WAPE) was 9.87% for Extra Trees and 9.40% for the same-month rule. A planner interested only in national demand should keep that simple benchmark. See the [monthly totals](../results/final/national_test.csv) and [national scores](../results/final/national_metrics.csv).
- **April 2026.** The largest national miss was an overestimate of 59,042 arrivals. Extra Trees predicted 194,685 and SLTDA recorded 135,643. The forecast could see arrivals only through February. The data alone cannot establish the cause of the drop.

## Which inputs mattered?

After scoring, the script shuffled each of six groups of related predictors together across the test rows 25 times, using seed 42. It kept the seasonal starting estimate fixed. Shuffling market growth increased MAE the most, by 49.73 arrivals on average. Calendar inputs came next at 35.51. The [permutation results](../results/final/importance.csv) show how sensitive the fitted correction was to those inputs. Correlations between predictors and unrealistic combinations after shuffling limit what can be inferred. These diagnostics did not change the model settings.

## January 2027 forecast

After testing, a fresh Extra Trees model used all 2,193 labelled rows, including December 2025 and the 2026 observations. Using data through November 2026, it forecasts **261,180 arrivals** in January 2027, down 5.82% from 277,327 in January 2026. The estimate for India is 56,929. The [forecast table](../results/final/forecast.csv) keeps all 51 estimates at full precision. Round the total after summing. These are planning estimates. The available history excludes December 2026, and January 2027 has no observed outcome in this dataset.

## Reproduce

After building the model table and running both validation scripts, use the project environment from the repository root.

```powershell
python final_evaluation.py
python -m unittest discover -s tests -v
```

The [evaluation script](../final_evaluation.py) creates the reports and [summary](../results/final/summary.json). The [model helper](../forecast_model.py) saves two fitted models. The historical fit in `models/evaluation.pkl` can replay the test forecasts. The refitted model in `models/deployment.pkl` is for future forecasts. Only load trusted model files generated locally. Running the evaluation again rebuilds both models. The [diagnostic code](../error_analysis.py) generates the chart and error tables. The [tests](../tests/test_final_evaluation.py) check the selection, time boundaries, scores, saved models and forecast totals.

## Sources and assistance

The original monthly figures come from the [Sri Lanka Tourism Development Authority](https://www.sltda.gov.lk/en/tourist-arrivals-from-all-countries). The [data notes](../data/processed/README.md) describe cleaning. The model comparisons and linked implementation notes document the libraries and settings. OpenAI ChatGPT assisted with code, analysis, tests and documentation.
