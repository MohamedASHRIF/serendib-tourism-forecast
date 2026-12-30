# Monthly tourist arrivals by source market

[Country and month records](country_month.csv) contain 11,314 observations from January 2022 through November 2026. Each row records the number of arrivals in Sri Lanka from one source market in one month. The last year covers January through November only.

## Reproduce the files

Run these commands from the project root with the Python environment active. The inspection creates the source summary that the tests use.

```powershell
python inspect_sources.py
python clean_data.py
python -m unittest discover -s tests -v
```

The cleaner reads the first worksheet in each [SLTDA workbook](../sources.csv). It locates the Country heading, skips repeated page headings and checks the numbered rows. It writes the three CSV files here after the country and national totals agree. The original spreadsheets stay unchanged.

## Column guide

| Column | Meaning |
| --- | --- |
| month | Reporting month in YYYY-MM format |
| source_label | Original country label with outer whitespace removed |
| market | Label after spacing and spelling adjustments using the [name mapping](../market_aliases.csv) |
| arrivals | Nonnegative integer count of arrivals |
| workbook, sheet, excel_row | Source file, worksheet and one-based row number in Excel |
| inferred_zero | 1 for a verified blank filled with zero, 0 for a value read directly from the workbook |

## How missing values were handled

The [missing-value audit](missing_audit.csv) records the evidence for each fill. A blank is eligible only if it is the sole blank in both its row and month column. The other reported values must add up to the published total in each direction.

| Source cell | Country and month | Other months in the row | Other markets in the column |
| --- | --- | ---: | ---: |
| 2022.xlsx, J72 | Guatemala, July 2022 | 16 of 16 | 47,293 of 47,293 |
| 2023.xlsx, G134 | Papua New Guinea, May 2023 | 41 of 41 | 83,309 of 83,309 |

In both cases zero is the only value consistent with both totals. The [monthly audit](monthly_audit.csv) compares the cleaned counts with all 59 national totals. Every difference is zero.

## Interpretation and limits

The 229 trimmed source labels become 204 market labels. For example, Viet Nam and Vietnam share one label. The 2024 entry Congo remains separate because the label does not specify which republic it refers to. The 2022 workbook lists Republic Of Zimbabwe and Zimbabwe separately, so both are retained pending clarification. The market count therefore describes the labels used in this dataset.

Coverage changes by year. An absent market row is unknown and the cleaner never inserts a zero for it. Counts measure arrivals, so one traveller may contribute more than once.

## Attribution

The Sri Lanka Tourism Development Authority publishes [Tourist Arrivals from All Countries](https://www.sltda.gov.lk/en/tourist-arrivals-from-all-countries). The [source notes](../README.md) document the releases. The cleaner uses [openpyxl](https://openpyxl.readthedocs.io/en/stable/) and the [Python standard library](https://docs.python.org/3/library/). OpenAI ChatGPT assisted with the cleaning code, tests and documentation.
