# Early SPY move and relative risk

December 29 call saved at 11:34:22 UTC. Estimated probability of an
absolute DBC minus SPY price return gap of at least one percentage point
from 09:35 to 15:50 Eastern is 22.16% versus 25.59% without the signal.
No direction prediction or orders. The local monitor scores both by
squared probability error using adjusted minute opens after 21:07 UTC.

Use the last SPY minute close in 06:00 through 06:09 Eastern versus
the previous final regular minute close. Group absolute moves at or
above 0.5% separately. Add one event and one non-event to the overall
count and shrink each group toward that rate with 20 observations.
Skip missing prints. Freeze rates for each block, using only earlier
blocks after 50 usable sessions. Run python -m analysis.spy_early_risk
with the local minute archives.

Of 460 possible sessions, 424 were usable. Relative to the pooled
baseline the mean squared error fell 0.00788 in quarterly samples but
rose 0.00162 in DBC leader samples. Thresholds were exploratory.
The selected periods need not represent ordinary trading days. A single
forward score cannot establish calibration.
