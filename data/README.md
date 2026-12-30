# SLTDA source workbooks

The Sri Lanka Tourism Development Authority (SLTDA) publishes [Tourist Arrivals from All Countries](https://www.sltda.gov.lk/en/tourist-arrivals-from-all-countries). The five Excel releases in [sources.csv](sources.csv) cover January 2022 through November 2026. The snapshot dates from 29 December 2026. The 2026 release has 11 months. Comparing its total directly with a full year would be misleading.

## Reproduce the check

From the project root, install the packages in `requirements.txt` and run `python inspect_sources.py` with the project's Python environment active.

The script reads `data/raw/2022.xlsx` through `data/raw/2026.xlsx`. Git ignores the workbooks. On a fresh clone, the script downloads missing files from the SLTDA URLs in [sources.csv](sources.csv). It checks each file against its recorded SHA-256 digest before reading it. If a file differs, preserve your copy and check the release and period against the original. A revised workbook needs a separate review before changing its digest. If a download fails, the SLTDA archive above provides manual Excel downloads.

## What the script checks

The first worksheet lists country names beside monthly counts. The heading moves between years and can repeat within a sheet. The script looks for the Country heading and counts rows with a numeric rank. Each month's observed entries must sum to the published monthly total, and those totals must add up to the published figure for the period.

[The inspection summary](source_summary.csv) contains one row per workbook. The fields give the year, months covered, number of country rows, number of monthly cells including blanks, number of blanks and arrivals for the period. A country may appear in several workbooks. The summary counts cells before any cleaning.

The script prints the location of each blank and leaves the workbook unchanged. A separate cleaning step will check those entries against the corresponding country totals.

## Sources and tools

SLTDA supplies the figures. The inspection uses [openpyxl](https://openpyxl.readthedocs.io/en/stable/) and the [Python standard library](https://docs.python.org/3/library/). OpenAI ChatGPT assisted with the inspection script, checks and documentation.
