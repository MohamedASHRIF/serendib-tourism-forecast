# Running Serendib locally

The dashboard forecasts Sri Lanka's tourist arrivals by source market. It runs on the computer hosting the trained model. No online API, external chart service or additional Python package is required once the project environment is installed.

## Start the dashboard

Use Python 3.12 and the project's existing environment. From the root folder in Windows PowerShell, run the following commands.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe app.py --open
```

Alternatively, double-click [Run_Windows.bat](../Run_Windows.bat). The launcher can create the virtual environment and install the project's requirements on first use. That first installation needs internet access. Keep the console open while using the app.

Visit [http://127.0.0.1:8765/](http://127.0.0.1:8765/) in a browser on the same computer. Press Ctrl+C in the terminal to stop the server. If the port is busy, launch the app with `python app.py --port 8766 --open` from the activated environment. On macOS or Linux, run `.venv/bin/python app.py --open` with the same dependencies installed.

## Try a forecast

| Action | Expected result |
| --- | --- |
| Start with All markets | January 2027 estimate of 261,180, down 5.82% from January 2026 |
| Select India | November observation of 68,096 and January estimate of 56,929 |
| Enter 10 in November change | Hypothetical November input of 74,906 and January estimate of 57,530 |
| Choose Reset | Return to the India baseline of 56,929 |
| Choose All markets | Return to 261,180 |
| Open Test results with Extra Trees | National WAPE of 9.87% for January to November 2026 |

The green series shows observed arrivals. The orange forecast is two months after the last observation. December 2026 has no observation in this snapshot. Inspect a point with the pointer or focus the chart and use the arrow keys. Change the range with 1Y, 3Y or All.

The percentage beside the main estimate compares it with January 2026. The **Forecast change** field compares the scenario with the unchanged January 2027 forecast. The two percentages answer different questions. All changes are computed before rounding the displayed counts.

The slider accepts whole percentages from −30 to +30. Each affected November count is rounded to the nearest integer, with halves rounded up. The application rebuilds the predictors and runs the model on a copy of the panel. A change for one country can affect forecasts elsewhere because some predictors use national totals. Choosing a different market resets the scenario. The simulation shows sensitivity to an input and cannot establish a causal effect.

Select a market row to inspect it. Search and sort the table to compare groups. **Export CSV** downloads all 51 groups, even when the table is filtered. The file records the selected market, percentage, original and hypothetical inputs, full-precision forecasts and reference values.

## Interpret the historical test

The chart compares 11 monthly observations for the selected market or national total with one of eight methods. The comparison table scores all 561 market-months. Aggregating first lets errors in opposite directions cancel. This is why the market-level and national percentages differ. The test uses stored predictions from the fit through November 2025. The forecast uses the separate Extra Trees fit through November 2026. Changing a scenario does not alter the test results.

## Files and local endpoints

- [app.py](../app.py) serves the dashboard on the loopback address. Use the printed URL instead of opening the HTML directly.
- [dashboard.py](../dashboard.py) checks the processed panel, saved predictions and deployment model, then recalculates scenarios using [forecast_model.py](../forecast_model.py).
- [GET /health](http://127.0.0.1:8765/health) checks the local server. [GET /api/data](http://127.0.0.1:8765/api/data) returns chart and evaluation data.
- [GET /api/forecast?market=0&shift=10](http://127.0.0.1:8765/api/forecast?market=0&shift=10) runs the India example. IDs follow the [panel columns](../data/processed/panel.csv) after the month field. Use −1 for all markets or 0 to 50 for one group. The two response arrays use that same order.
- [Application tests](../tests/test_app.py) cover model consistency, date alignment, scenario limits, reset and local requests.

Only load a trusted deployment pickle produced by the project. If the model or results are missing or stale, follow the [evaluation instructions](FINAL_EVALUATION.md) and restart the server. The app reads the processed data, the model and the final results. It does not require the original Excel files.

## Portable offline copy

Run these commands from the repository root after installing the usual requirements.

```powershell
.\.venv\Scripts\python.exe export_offline.py
Invoke-Item .\dist\Serendib.html
```

[The exporter](../export_offline.py) verifies the dashboard data and saves the interface, fonts, observations, historical test predictions and fitted tree splits in one file. [The browser code](../web/offline.js) rebuilds the 18 inputs, traverses the 180 trees and replays the baseline against the saved predictions before displaying the results. Only the outbound source links need a connection. The file is a snapshot. Generate it again after changing the model, data or interface.

The portable copy shows **Offline model**. The Python server shows **Local model**. In either version, selecting All markets and entering 10 gives a total of 264,051. The India row then shows 57,477. Select India first and enter 10 to change only that market and obtain 57,530. The national predictors differ between these two cases.

## Data and credits

Figures come from the [Sri Lanka Tourism Development Authority](https://www.sltda.gov.lk/en/tourist-arrivals-from-all-countries). The interface uses locally bundled DM Sans under the [SIL Open Font License](../web/fonts/OFL.txt). OpenAI ChatGPT assisted with the application code, interface design, testing and documentation.
