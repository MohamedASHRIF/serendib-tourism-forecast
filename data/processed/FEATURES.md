# Serendib forecasting dataset

[Open the model table](model_table.csv) · [Monthly counts by group](panel.csv) · [Source files](../sources.csv) · [Cleaning notes](README.md)

## What one row means

Each row describes one source market or group for one target month. The task is to estimate how many tourist arrivals Sri Lanka will record two months after the most recent observed month. The input comes from the Sri Lanka Tourism Development Authority's [Tourist Arrivals from All Countries](https://www.sltda.gov.lk/en/tourist-arrivals-from-all-countries), covering January 2022 to November 2026.

The [cleaned data](country_month.csv) contain 11,314 country-month records. The 50 markets with the highest arrival totals in **2022 alone** accounted for 695,643 of 719,978 arrivals that year (96.62%). They keep their own columns. The remaining counts form one column named Other markets. This rule fixes membership before the first training target. It does not use the 2026 rankings from the descriptive analysis.

The panel contains 59 months and 51 groups. Each target requires 15 observed months and a two-month forecast horizon. This leaves 43 eligible target months, May 2023 through November 2026. The result is **2,193 rows and 25 columns**.

## Worked example

For India in May 2023, the available history runs from January 2022 through March 2023. The model can use March's 18,959 arrivals, the 5,562 observed in May 2022 and the January to March 2023 average of 15,477.33. The starting estimate is 0.8 × 5,562 + 0.2 × 15,477.33, or about 7,545. The actual count of 23,016 is attached after the inputs have been calculated. April 2023 is outside the information available for that forecast.

For January 2027, the same procedure uses counts through November 2026. India's seasonal reference is 52,061 and the three-month mean is 60,746, giving a starting estimate of 53,798. The model table excludes this future month because no actual count is available.

## Column guide

Only the 18 names in the Python list `FEATURES` are model inputs. These seven additional columns identify a row, provide reference estimates or supply the outcome.

| Column | Definition |
| --- | --- |
| target_month | Month to be forecast, formatted YYYY-MM |
| as_of | Latest month of observed arrivals available to the forecast |
| market | Source market or Other markets |
| latest | Most recent observed count |
| seasonal | Count in the same calendar month one year before the target |
| anchor | Starting estimate using 80% of seasonal and 20% of the latest three-month average |
| actual | Observed arrivals for the target month, used as the outcome |

### The 18 model inputs

Let L(k) be a market's arrivals k months before the target month. For example, L(2) is the latest available count. N(k) is the national total for the same month. Define log level g(x) = ln(x + 10) and change d(x,y) = g(x) − g(y). Adding 10 keeps the log defined for zero counts.

R averages L(2) through L(4). P averages L(14) through L(16), the corresponding months one year earlier. A averages L(2) through L(13). RN and PN are the national equivalents of R and P.

| Input | Calculation |
| --- | --- |
| season_sin | Sine of 2π × (target month number − 1) / 12 |
| season_cos | Cosine of the same angle |
| days | Calendar days in the target month |
| log_latest | g(L(2)) |
| log_recent | g(R) |
| log_year_ago | g(L(12)) |
| log_level | g(A) |
| recent_yoy | d(R, P) |
| latest_yoy | d(L(2), L(14)) |
| short_change | d(L(2), mean of L(3) through L(5)) |
| recent_vs_level | d(R, A) |
| year_ago_vs_level | d(L(12), A) |
| prior_season_step | d(L(12), P) |
| volatility | Population standard deviation of the twelve log levels from L(2) to L(13) |
| log_share | d(R, RN) |
| national_yoy | d(RN, PN) |
| national_short_change | d(N(2), mean of N(3) through N(5)) |
| national_season_step | d(N(12), PN) |

## Use and limitations

Keep every market for a target month in the same time partition. The two-month delay is an assumption about data availability. Later revisions to published counts may change a historical evaluation. The short history covers only a few seasonal cycles. Combining smaller markets hides their individual patterns, and the data do not measure flight capacity, policy changes or future disruptions.

From the repository root, run `python build_features.py` after cleaning the data. Run `python -m unittest discover -s tests -v` to check the time boundary, inputs, totals and saved rows. The inputs use the [Python standard library](https://docs.python.org/3/library/) and the earlier cleaned SLTDA records. OpenAI ChatGPT assisted with code, testing and documentation.
