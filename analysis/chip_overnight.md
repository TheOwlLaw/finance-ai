# Overnight rotation versus holding SPY

This secondary forward comparison uses the [same frozen decisions](chip_rotation.md) over all 20 sessions from December 30, 2026 to January 28, 2027. The [historical cost analysis](chip_hurdle.md) motivated the change. No broker orders are submitted.

The hypothesis is that the news rule ends above both trend alone and holding SPY after modeled costs. Start each portfolio at one unit of cash. At each adjusted open, sell the previous fund and buy the next only when the premarket choice changes. A missing or unusable search leaves that portfolio unchanged, including initial cash. The benchmark buys SPY at the first open regardless of search coverage. Charge 10 basis points per sale and per purchase. Ignore interest, spreads and taxes.

Wait until 16 minutes after the close. Use a single adjusted price history through the measurement date for both funds to avoid mixing adjustment bases. Each displayed return assumes liquidation at that close. Daily snapshots replay from inception, so intermediate liquidation costs do not accumulate. Preserve each snapshot and check earlier decision identities before extending the series. Price revisions can affect later snapshots.

Report missing searches and days with different selections. A return difference driven by a missed opening is not evidence about news. Zero differing choices cannot establish an advantage from the news filter. The intraday experiment uses different prices and exposure, so its difference from overnight performance cannot be attributed solely to turnover.

## Sensitivity to individual decisions

Compare news with trend before and after modeled costs. For each date on
which the picks differ, replace only that news pick with trend and replay
the whole portfolio, including subsequent missing days and all switches.
Compare each revised return with trend and holding SPY. These changes
can interact, so the differences cannot be summed. This diagnostic does
not change the frozen picks or establish statistical significance.
