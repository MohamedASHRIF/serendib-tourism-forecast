# Data, methods and software

## Sri Lankan tourism data

Sri Lanka Tourism Development Authority (SLTDA). [Tourist Arrivals from All Countries](https://www.sltda.gov.lk/en/tourist-arrivals-from-all-countries). The project uses four full calendar years from 2022 to 2025 and the January to November 2026 Excel release. The snapshot was collected on 29 December 2026.

- [Source manifest](data/sources.csv) gives the five workbook URLs, month counts and file digests.
- [Source checks](data/README.md) and [cleaning notes](data/processed/README.md) document the treatment of labels and blanks.
- [Data card](data/processed/FEATURES.md) defines the 25 columns of the [model table](data/processed/model_table.csv). The features, estimates and scenarios are project calculations. SLTDA provides the underlying counts.

## Forecasting and evaluation

- Geurts, P., Ernst, D. and Wehenkel, L. (2006). [Extremely randomized trees](https://doi.org/10.1007/s10994-006-6226-1). *Machine Learning*, 63, 3–42. The deployment model averages randomized regression trees.
- Hyndman, R. J. and Athanasopoulos, G. (2021). [Forecasting: Principles and Practice, 3rd ed., chapter 5](https://otexts.com/fpp3/toolbox.html). OTexts. The seasonal comparison and chronological evaluation follow the forecasting principles described there.
- The 80/20 anchor, offset of 10, candidate settings, validation dates and scenario range are project choices. See [baseline methods](analysis/BASELINES.md), [advanced methods](analysis/ADVANCED_MODELS.md) and [test evaluation](analysis/FINAL_EVALUATION.md) for the precise experiment.

## Implementation

| Use | References |
| --- | --- |
| Data extraction, dates, CSV files and local server | [Python 3.12](https://docs.python.org/3.12/), [openpyxl](https://openpyxl.readthedocs.io/en/stable/) |
| Numerical operations and feature tables | [NumPy](https://numpy.org/doc/), [SciPy](https://docs.scipy.org/doc/scipy/), [pandas](https://pandas.pydata.org/docs/) |
| Benchmarks and deployed ensemble | [Ridge](https://scikit-learn.org/1.8/modules/generated/sklearn.linear_model.Ridge.html), [Random Forest](https://scikit-learn.org/1.8/modules/generated/sklearn.ensemble.RandomForestRegressor.html), [Extra Trees](https://scikit-learn.org/1.8/modules/generated/sklearn.ensemble.ExtraTreesRegressor.html) |
| Alternative ensembles | [CatBoost](https://catboost.ai/docs/en/concepts/python-reference_catboostregressor), [LightGBM](https://lightgbm.readthedocs.io/en/v4.6.0/pythonapi/lightgbm.LGBMRegressor.html) |
| Metrics, feature diagnostics and figures | [scikit-learn regression metrics](https://scikit-learn.org/1.8/modules/model_evaluation.html#regression-metrics), [permutation importance](https://scikit-learn.org/1.8/modules/permutation_importance.html), [Matplotlib](https://matplotlib.org/stable/) |
| Runtime and browser interface | [six](https://six.readthedocs.io/), [MDN Web APIs](https://developer.mozilla.org/en-US/docs/Web/API), [DM Sans](https://github.com/googlefonts/dm-fonts) under the [SIL Open Font License](web/fonts/OFL.txt) |

[Runtime requirements](requirements.txt) and [chart requirements](requirements-eda.txt) record the package versions. The standalone export embeds the font licence and evaluates the fitted tree splits in JavaScript. The Python server uses the saved scikit-learn estimator.

## Assistance

OpenAI ChatGPT helped develop and review code, run experiments, design tests and prepare documentation and presentation material. Google Antigravity assisted with repository edits. The linked data, scripts, saved predictions and tests make the calculations available for independent checking.
