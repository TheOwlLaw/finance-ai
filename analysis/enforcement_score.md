# Enforcement reports and same-session underperformance

The prospective prediction is that a named stock will finish behind both SPY and its sector fund, measured from the first eligible simulated entry until five seconds before the session close. The comparison begins with the December 29, 2026 opening window. The original individual source monitors retain their own eligibility rules and end dates.

The dashboard combines forward observations from the SEC and FTC release feeds and the White House settlement monitor. The historical Google example and initial feed snapshots are excluded. Select the earliest eligible entry for each stock and session. Break exact ties in SEC, FTC, White House order. This avoids counting the same price path repeatedly, but can merge unrelated events or count a later recap in a different session. A missing or rejected price leaves that selection unscored. Later reports never replace it.

The underlying simulations buy at the ask and sell at the bid with an additional 0.10% cost per fill. A hit requires strictly negative gaps versus both controls beyond a numerical tolerance of 0.000000001 percentage point. Average measured stocks within each session before averaging sessions. The result describes relative long returns and cannot establish short-sale profitability. Charges are allegations, and releases can also resolve uncertainty.

The dashboard reads local evidence only. It withholds the combined view when either direct scan is more than 45 minutes old. The monitors have finite collection windows. After collection ends the underlying archives remain available for analysis.
