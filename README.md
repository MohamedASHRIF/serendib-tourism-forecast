# Serendib

Can monthly arrivals from each source market help a Sri Lankan tour operator plan two months ahead? The first step is to check how the Sri Lanka Tourism Development Authority (SLTDA) records tourist arrivals.

## Data source

Use the 2022 Excel edition of [Tourist Arrivals from All Countries](https://www.sltda.gov.lk/en/tourist-arrivals-from-all-countries), published by SLTDA. Save the [2022 workbook](https://www.sltda.gov.lk/storage/common_media/Tourist%20Arrivals%20All%20Countries%20-%202022%28Jan%20-%20Dec%29862066154.xlsx) as `data/raw/2022.xlsx` if it is missing. Git ignores the original file. The [PDF edition](https://www.sltda.gov.lk/storage/common_media/Tourist%20Arrivals%20All%20Countries%20-%202022%28Jan%20-%20Dec%29585362286.pdf) gives a second way to check the published figures.

## Run the inspection

Use Python 3.12. In Windows PowerShell, open the project folder and run these commands.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe inspect_2022.py
```

The script reads numbered country rows and skips repeated headings. It compares the sum of the annual country totals with the published national total. It lists blank monthly cells separately and leaves the source file unchanged.

Matching annual figures do not establish that every monthly value is correct. A useful next check is to compare each month's country counts with its published total.

## Tools and assistance

The inspection uses [Python](https://docs.python.org/3.12/) and [openpyxl](https://openpyxl.readthedocs.io/en/stable/). OpenAI ChatGPT helped prepare the initial inspection script, run checks and draft this README.

## Forecasting dataset

[Model dataset](https://github.com/MohamedASHRIF/serendib-tourism-forecast/blob/main/data/processed/model_table.csv)

[Data card](data/processed/FEATURES.md)

[Exploratory analysis](analysis/README.md)

Run `python build_features.py` after cleaning the data.

The script builds 18 input features for each of 51 source groups,
using observations available two months before the forecast month.

## Baseline evaluation

The project now compares five forecasting baselines:

- Latest observed count
- Same month last year
- Seasonal blend
- Ridge regression
- Random Forest regression

Models are evaluated across four chronological validation windows, with January to November 2026 reserved for final testing.

```powershell
python -m pip install -r requirements.txt
python train_baselines.py
python -m unittest discover -s tests -v
```

- [Baseline analysis](analysis/BASELINES.md)
- [Baseline metrics](results/baselines/metrics.csv)

## Baseline evaluation

The project now compares five forecasting baselines:

- Latest observed count
- Same month last year
- Seasonal blend
- Ridge regression
- Random Forest regression

Models are evaluated across four chronological validation windows, with January to November 2026 reserved for final testing.

```powershell
python -m pip install -r requirements.txt
python train_baselines.py
python -m unittest discover -s tests -v
```

- [Baseline analysis](analysis/BASELINES.md)
- [Baseline metrics](results/baselines/metrics.csv)

## Advanced model validation

The project adds three gradient-boosted and randomized tree regressors:

- Extra Trees Regressor
- CatBoost Regressor
- LightGBM Regressor

These models are compared against the five existing baselines using the same four chronological validation windows. January–November 2026 remains reserved for final testing.

```powershell
python -m pip install -r requirements-eda.txt
python train_baselines.py
python train_advanced.py
python -m unittest discover -s tests -v
```

- [Advanced models analysis](analysis/ADVANCED_MODELS.md)
- [Advanced model comparison](results/advanced/comparison.csv)
- [Advanced model comparison chart](results/advanced/comparison.png)

## Final evaluation

Model selection uses the four chronological validation windows, and the selected model is evaluated on the reserved January to November 2026 holdout period. The evaluation script saves both the evaluation and deployment model files and produces the January 2027 forecast.

```powershell
python final_evaluation.py
python -m unittest discover -s tests -v
```

- [Final evaluation analysis](analysis/FINAL_EVALUATION.md)
- [Final evaluation metrics](results/final/metrics.csv)
- [Actual vs. predicted chart](results/final/actual_vs_predicted.png)
- [January 2027 forecast](results/final/forecast.csv)

## Local prediction dashboard

Start the local prediction dashboard from the project folder or with `Run_Windows.bat`, then open `http://127.0.0.1:8765/`. Press `Ctrl+C` in the terminal to stop the server.

```powershell
python app.py --open
python -m unittest discover -s tests -v
```

The dashboard supports interactive market selection, historical arrival charts, November 2026 scenario adjustments from `-30%` to `+30%`, January 2027 predictions, historical model comparisons, and CSV export.

- [Local dashboard guide](analysis/LOCAL_APP.md)
