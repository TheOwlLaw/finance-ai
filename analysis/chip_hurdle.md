# Can daily sector trading clear the cost of holding SPY?

Use adjusted daily prices from January 2016 through December 17, 2026. Starting after the first 20 sessions, take the first available nonoverlapping blocks of 20 full sessions, skipping blocks that would include a shortened day. This yields 124 periods. Each starts in cash and ends with liquidation. Compare against buying SPY at the first open and selling at the last close.

The trend rule selects the stronger of SOXX and SPY from the open 20 sessions back through the prior close. Ties select SPY. The intraday version enters at every open and sells at every close. The overnight version holds until the choice changes, switching at the next open. This changes both overnight exposure and costs.

The hindsight ceiling replaces SOXX with SPY whenever SPY does better that day. It can never replace SPY with SOXX. It is the best possible result for any chip headline filter restricted to that substitution on these daily prices. It cannot be traded. No historical headlines are inferred.

Median differences versus holding SPY are in percentage points. Parentheses count strict wins among 124 blocks, excluding differences within 1e-10 percentage points of zero.

| Cost per fill | Daily SPY | Daily trend | Daily hindsight ceiling | Overnight trend |
|---|---:|---:|---:|---:|
| 0 bp | -0.947 (35) | -1.201 (47) | +2.906 (101) | 0.000 (56) |
| 10 bp | -4.652 (8) | -4.885 (17) | -0.942 (54) | -0.344 (50) |
| 30 bp | -11.682 (1) | -11.795 (1) | -8.159 (7) | -0.993 (44) |

At 10 bp, holding overnight beat daily trend in 112 periods with a median four fills versus 40. Even with lower turnover the median gap to holding SPY was negative. Keep the intraday experiment for isolating the effect of news. Do not interpret beating intraday SPY as beating buy-and-hold.

Daily open and close prices differ from the prospective 9:35 entry and near-close quotes. Spreads are omitted, historical samples have informed other research, and no guarantee applies to future blocks. Reproduce with python -m analysis.chip_hurdle using the archived chip leadership panel and December 29 attention calendar.
