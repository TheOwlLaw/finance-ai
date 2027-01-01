# Daily chip export attention test

Freeze the comparison before the December 30, 2026 open. The December 29 headline motivated the test and is excluded. The broker calendar contains 20 regular sessions through January 28, 2027.

Hypothesis: the fraction of days on which the absolute SOXX minus SPY open-to-close return exceeds its preceding 20-session median is higher when the search finds fresh qualifying coverage. Compare hits divided by measured days separately in the two groups. If either denominator is zero the contrast is undefined. The outcomes share lookback periods. This small observational test cannot demonstrate causality or a profitable direction.

The local impact forecast process checks every five minutes. Keep the first completed registration from 8:45 am inclusive until 9:15 am exclusive Eastern. Use the existing chip_sector query and title classifier with six-hour freshness. One or more distinct qualifying headlines defines the attention group. A nonempty response with no fresh match defines the comparison group. A failed download can retry within the window. Empty feeds and invalid publication times on matching articles are unusable. Missed windows cannot be backfilled. The search may omit coverage or surface repeated reporting.

Archive the report, 20 earlier adjusted daily bars per fund, threshold and group together. After 4:16 pm Eastern, bind each outcome to its registration. The dashboard reads the archives without contacting a broker. The experiment submits no orders. Current observation counts appear under Chip export headlines vs comparison days.
