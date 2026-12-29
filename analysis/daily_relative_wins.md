# Daily wins against SPY

On December 28, 2026 the selected leader DBC beat SPY on 8 of 21
close-to-close returns. Would switching to SPY below half improve results?
The decision uses only completed sessions before each simulated open.

Median cumulative return differences in percentage points across 21
overlapping rebalance schedules, with 10 basis points per side.

| Sample | Change vs original | Modified vs SPY | Schedules improved | Change if applied only to DBC |
| --- | ---: | ---: | ---: | ---: |
| Jan 2007 to Dec 2016 | -51.41 | +0.93 | 7/21 | +4.36 |
| Jul 2017 to Dec 21, 2026 | +61.22 | -48.70 | 16/21 | -4.27 |

At 30 basis points the changes vs original were -60.60 and +32.69.
Keep the trial unchanged. The sign reversed across periods and the
more recent result still trailed SPY. DBC alone triggered a median
of just two and seven switches respectively. Schedules share prices
and cannot be counted as independent trials. This exploratory comparison
uses different historical data sources across periods.

Run python -m analysis.daily_relative_wins with the local research archives.
