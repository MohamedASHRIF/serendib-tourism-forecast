# Tourist arrivals in Sri Lanka

Sri Lanka recorded **2,082,843 arrivals from January to November 2026**, down 20,750 (0.99%) from the same months in 2025. Arrivals from India grew by 92,925 over those months. A tour operator looking only at the national change could miss that growth.

The analysis uses the [11,314 cleaned observations](../data/processed/country_month.csv) from the [Sri Lanka Tourism Development Authority](https://www.sltda.gov.lk/en/tourist-arrivals-from-all-countries). The snapshot ends in November 2026. The [cleaning notes](../data/processed/README.md) explain how the two blank cells were handled.

## When did arrivals peak?

February 2026 had the highest monthly count in this series, with 279,328 arrivals. By April it had fallen to 135,643. The data show when the decline occurred. Identifying a cause would require additional evidence.

![Monthly national arrivals from January 2022 through November 2026](trend.png)

[Monthly arrivals and year-on-year differences](monthly.csv) · [Comparable annual periods](yearly.csv)

## Where did the annual comparison change direction?

January and February together recorded 63,677 more arrivals than in the same months of 2025. March and April together recorded 84,284 fewer. The net gap after the first four months was therefore 20,607 fewer arrivals. By November it was 20,750.

![Monthly differences between 2026 and 2025 from January through November](changes.png)

The comparison uses January through November for every year. The 2025 value of 2,103,593 excludes December's 258,928 arrivals. The 2026 full-year field stays empty because December is unavailable.

## Which months tend to be busy?

For each complete year, divide the month's count by that year's average monthly count and multiply by 100. A value of 120 means the month was 20% above that year's average. Averaging these indices gives each year the same weight.

December had the highest average index, about 150. May had the lowest, about 63. This pattern is based on four complete years. The relative height of a month can also reflect growth within a year.

![Monthly indices for each complete year and their arithmetic mean](seasonality.png)

[Monthly indices for 2022 to 2025](seasonality.csv)

## Which markets contributed most?

India accounted for 27.26% of arrivals between January and November 2026. The ten largest source markets together accounted for 70.08%. The ranking is by arrival count. The last column compares each market with the same eleven months of 2025.

![Leading ten source markets with arrival counts, shares and percentage changes](markets.png)

[All 194 source markets recorded in 2026](markets.csv). Shares use Sri Lanka's January to November total as the denominator. A missing comparison period stays blank, and a zero baseline has no percentage change.

## Using these results in forecasting

The charts describe the historical snapshot. The 2026 ranking must stay separate from model selection. When building forecasting features, choose the market groups using earlier data and use only information that was available at each forecast date.

## Reproduce the analysis

From the repository root, with the project environment active, run the following commands. The script checks monthly counts against the [59 published totals](../data/processed/monthly_audit.csv) before creating the four charts and four CSV tables.

```powershell
python -m pip install -r requirements-eda.txt
python explore_data.py
python -m unittest discover -s tests -v
```

[explore_data.py](../explore_data.py) computes the summaries using the [Python standard library](https://docs.python.org/3/library/). [eda_charts.py](../eda_charts.py) draws the charts with [Matplotlib](https://matplotlib.org/stable/). OpenAI ChatGPT assisted with code, calculations, chart design, testing and documentation.
