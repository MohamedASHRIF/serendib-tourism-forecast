# Serendib

Serendib forecasts tourist arrivals in Sri Lanka by source market two months ahead. A tour operator planning January airport pickups can compare demand across markets before the December figures are available.

[Model dataset](https://github.com/MohamedASHRIF/serendib-tourism-forecast/blob/main/data/processed/model_table.csv) · [Data card](data/processed/FEATURES.md) · [Results](analysis/FINAL_EVALUATION.md) · [App guide](analysis/LOCAL_APP.md) · [References and assistance](REFERENCES.md)

## Run the local app

Use Python 3.12. The processed data, trained models and evaluation results are included. The first installation needs internet access. Only load trusted model files. On Windows, double-click [Run_Windows.bat](Run_Windows.bat) or run these commands from the repository root in PowerShell.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py --open
```

On macOS or Linux, create the environment with `python3.12 -m venv .venv` and use `.venv/bin/python` in place of the Windows executable. Open [the local dashboard](http://127.0.0.1:8765/) and keep the server running. Press Ctrl+C in the terminal to stop it. If port 8765 is busy, add `--port 8766` to the app command. The server listens only on this computer.

### Try a scenario

1. All markets shows a January 2027 forecast of **261,180**, down 5.82% from January 2026. Observations end in November 2026. The chart leaves December unobserved.
2. Select **India**. The forecast is **56,929**. Enter **10** in November change. The hypothetical November input rises from 68,096 to 74,906 and the forecast changes to **57,530**.
3. Choose Reset. For a different scenario, select All markets and enter 10. The total becomes **264,051**. Shared national predictors make this different from changing India alone.
4. Export all 51 forecasts as CSV or open Test results to compare eight methods on recorded outcomes. Scenarios leave the historical data and evaluation unchanged.

## Verify the project and create a portable copy

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe export_offline.py
Invoke-Item .\dist\Serendib.html
```

The optional HTML file contains the chart code, local fonts, saved evaluation data and all 180 fitted trees. A browser can recalculate the scenarios without Python or a network connection. Source links still need internet access. After changing the model or dashboard, rebuild the export. The generated file stays outside version control.

## Data and preparation

The [Sri Lanka Tourism Development Authority](https://www.sltda.gov.lk/en/tourist-arrivals-from-all-countries) published the five [workbooks](data/sources.csv) in this snapshot. They cover January 2022 through November 2026. The [cleaning audit](data/processed/README.md) accounts for two verified zero values and reconciles all 59 monthly totals.

The 11,314 country-month records become 51 groups. The top 50 markets in 2022 remain separate and the rest form Other markets. A 15-month history ending two months before each target gives **2,193 labelled rows**, 25 columns and **18 model inputs**. See the [exploratory analysis](analysis/README.md) and [column definitions](data/processed/FEATURES.md).

## Model selection and test results

Each learner estimates a log correction to a starting value made from 80% of the same month last year and 20% of the latest three-month average. Extra Trees can capture interactions between calendar, growth and national demand. Averaging many randomized trees reduces reliance on any one split.

The [five baselines](analysis/BASELINES.md) and [three advanced models](analysis/ADVANCED_MODELS.md) used the same four time-ordered validation periods. Of 23 candidate configurations, Extra Trees had the lowest pooled validation MAE, **630.92** across 816 market-months. The selected model used 180 trees, maximum depth 12, minimum leaf size 3, feature fraction 0.85 and half the predicted log correction.

| Method | Validation MAE | Test MAE | Test RMSE | Test WAPE |
| --- | ---: | ---: | ---: | ---: |
| Extra Trees | 630.92 | 754.97 | 1,631.56 | 20.33% |
| CatBoost | 640.29 | 752.69 | 1,671.18 | 20.27% |
| Ridge | 754.14 | 740.96 | 1,691.36 | 19.96% |
| Same month last year | 726.70 | 841.58 | 1,975.16 | 22.67% |

The test covered 561 market-months from January to November 2026. Extra Trees cut market mean absolute error (MAE) by **10.29%** compared with the same month last year. Ridge had the lowest test MAE. Extra Trees had the lowest test root mean squared error (RMSE) and remained the choice made before testing. See [all eight scores](results/final/metrics.csv).

Only 24 of 51 groups improved on the seasonal rule. For national totals the seasonal rule had lower weighted absolute percentage error (WAPE), 9.40% versus 9.87%. The test covers only 11 months. Published counts may be revised and the model cannot anticipate disruptions or establish causal effects.

## Rebuild from source

Run this optional sequence in a separate working copy. It downloads missing original workbooks, checks their recorded hashes, regenerates charts and replaces fitted models and results. The app already runs with the included files. Use the saved release for the figures above. A fresh fit on another platform may differ slightly.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-eda.txt
.\.venv\Scripts\python.exe inspect_sources.py
.\.venv\Scripts\python.exe clean_data.py
.\.venv\Scripts\python.exe explore_data.py
.\.venv\Scripts\python.exe build_features.py
.\.venv\Scripts\python.exe train_baselines.py
.\.venv\Scripts\python.exe train_advanced.py
.\.venv\Scripts\python.exe final_evaluation.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The [historical evaluation](analysis/FINAL_EVALUATION.md) uses a fit through November 2025. December 2025 was excluded from that fit to respect the forecast horizon. For deployment a new fit uses all labelled rows through November 2026. The [January 2027 estimates](results/final/forecast.csv) have no observed outcomes in this snapshot.

## Credits

SLTDA supplies the original counts. [References and assistance](REFERENCES.md) lists the methods, libraries, font licence and the roles of ChatGPT and Google Antigravity.
