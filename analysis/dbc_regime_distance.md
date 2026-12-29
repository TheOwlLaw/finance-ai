# Cross-asset similarity and DBC leadership

The December 28, 2026 signal resembles five earlier DBC leadership periods. Four of the five favored DBC over SPY. The median 21-session advantage was 8.08 percentage points. Three entries came from 2022. Excluding that year as a sensitivity check left two wins and a median of -0.01 points. This estimate is unstable.

For each DBC signal, compare 63- and 126-session log returns for all eight trial assets divided by their own daily volatility times the square root of the horizon, then apply tanh. Rank previous DBC signals by Euclidean distance. Use five matches with nonoverlapping 21-session outcomes ending before the query's entire feature window. Their median gap predicts DBC minus SPY. Measure from the next open to the 21st close with 10 basis points per fill on each fund. Keep early Yahoo and later SIP price windows separate.

Starting with the first eligible 2017?2026 signal and skipping overlapping evaluation windows produced 29 cases. The model picked the winner 12 times versus 16 for always choosing DBC. Mean absolute error was 7.45 points versus 6.83 for a zero gap. Switching to SPY when the forecast was negative cost an average 1.11 points per case relative to DBC. Seven selected cases began from 2023 onward, with two correct predictions.

The sample is conditional on DBC leading. Historical matches can recur across decisions. This exploratory analysis does not establish independent odds, simulate the whole portfolio or change paper orders. Run python -m analysis.dbc_regime_distance with the local histories.
