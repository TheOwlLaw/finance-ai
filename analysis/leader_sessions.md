# Does the momentum winner lead SPY both overnight and during market hours?

On December 28, 2026 the DBC to SPY growth ratio over 126 intervals fell 5.696% overnight and rose 15.219% during regular hours. The two growth factors multiply to approximately 1.0866. These relative changes are not additive percentage point differences.

## Prospective disagreement

For the December 29 opening decision this research rule selects SPY. The paper trial retains DBC. If both enter that session, compare the existing SPY control with DBC over the first 21 sessions. No additional order or independent observation is created. If entry slips to a different session the December 29 comparison is missed.

## Historical test

Use the original positive momentum winner from the prior close. Replace a non-SPY winner with SPY unless both relative components are positive. Keep cash decisions. Enter at the next adjusted open, rotate every 21 sessions and liquidate at the last close. Charge each buy and sale. The overnight factor spans the prior close to the next open. The regular factor spans that open to its close. Reconcile their product against the full relative growth factor before each decision.

Each cell shows the median across 63 offsets of the mean 63-session return difference in percentage points. Parentheses count offsets with positive mean differences. Each offset uses complete nonoverlapping 63-session trials. Offsets share observations.

| Period | Cost per fill | Versus original | Versus SPY |
|---|---:|---:|---:|
| Aug 2006 to Dec 2016 | 10 bp | -0.086 (25) | +0.398 (41) |
| Jul 2017 to Dec 2022 | 10 bp | +1.467 (59) | -0.559 (4) |
| Jan 2023 to Dec 28, 2026 | 10 bp | +0.734 (50) | +1.477 (54) |
| Jul 2017 to Dec 28, 2026 | 10 bp | +1.024 (57) | +0.168 (39) |
| Jul 2017 to Dec 28, 2026 | 30 bp | +0.950 (57) | -0.167 (25) |

Only two nonoverlapping 21-session DBC holds in the recent period had the current regular-only pattern. DBC beat SPY once. The broader improvement does not establish a DBC-specific advantage. Cost sensitivity, repeated exploration of these histories and weak performance versus SPY before 2023 argue against changing the trial. Run python -m analysis.leader_sessions using the local adjusted histories.

## Paper scoring

The dashboard uses the existing paper allocations and the pinned 21-session broker calendar through January 28, 2027. Value both at consolidated midpoints five seconds before that close, keeping actual quantities, residual cash and modeled entry costs. This is a price return without a sale. It excludes distributions and assumes no splits. An unexpected corporate action requires manual review. The method differs from the historical open-to-close replay.

Require two verified terminal opening buys on December 29. Identify partial allocations and withhold the score if the portfolio changes during the period. The dashboard reports DBC minus SPY, so a negative result favors the alternate rule. This is one comparison shared with the main paper trial.

A supplemental comparison replays ordinary cash distributions with ex-dates after entry and through January 28 against actual opening quantities. Hold gross accruals in cash. These estimates cannot change paper buying power or the price score. After the closing quotes are eligible, the read-only monitor archives corporate actions once per UTC day while running through March 19. The dashboard labels the latest successful check because records may arrive late. A split, ambiguous payment or other unsupported action in the provider response withholds the comparison for review. A request failure may leave an older dated estimate visible.

## Does the timing help at fixed exposure?

Run python -m analysis.leader_session_controls. Within each offset, move
one SPY substitution to another block where the same fund won and was
held. Enumerate every such exchange preserving buy and sale counts.
Each alternative spends exactly the same number of sessions in each
fund and cash. Unlike the 63-session trials, this uses a continuous
portfolio of complete 21-session blocks at 10 bp per fill.

| Period | Annualized gap vs median swap (pp) | Offsets ahead / 21 | Annualized gap vs SPY (pp) | Swaps beaten | Median swaps |
|---|---:|---:|---:|---:|---:|
| Aug 2006 to Dec 2016 | -0.138 | 0 | -0.519 | 38.7% | 101 |
| Jul 2017 to Dec 2022 | +0.058 | 13 | -3.368 | 51.9% | 37 |
| Jan 2023 to Dec 28, 2026 | +0.753 | 18 | +5.388 | 61.5% | 25 |
| Jul 2017 to Dec 28, 2026 | +0.054 | 16 | +0.364 | 52.8% | 99 |

Figures other than counts of offsets are medians across overlapping
starts. Swaps use hindsight and differ by only two blocks. They measure
local timing sensitivity, not a deployable alternative or an independent
significance test. Recent strength reverses in the earliest sample.
Keep the December 29 disagreement as a prospective test.

## Which fund explains the improvement over original momentum?

Run python -m analysis.leader_session_funds. For each fund, calculate the
log gain from replacing it with SPY in every block where it won. The
mean gain times the actual number of replacements is the expected effect
of choosing those dates uniformly without hindsight. Timing is the actual
gross gain less this expectation. Report trading cost differences separately
because switching dates can change turnover. Check the sum against the
full portfolio replay at each start.

Annualized log percentage points, averaged across 21 overlapping starts.
The final column compares the entire rule with original momentum after
10 bp per fill. It includes all funds, not just the two shown.

| Period | DBC exposure | DBC timing | GLD exposure | GLD timing | Cost effect | Net vs original |
|---|---:|---:|---:|---:|---:|---:|
| Aug 2006 to Dec 2016 | -0.063 | +0.146 | +0.056 | +0.755 | -0.114 | -0.446 |
| Jul 2017 to Dec 2022 | -1.676 | +0.006 | +1.057 | -0.167 | -0.155 | +5.258 |
| Jan 2023 to Dec 28, 2026 | +1.146 | +0.603 | -3.157 | +4.595 | -0.162 | +3.164 |
| Jul 2017 to Dec 28, 2026 | -0.409 | +0.176 | -0.299 | +1.406 | -0.158 | +4.095 |

Recent GLD timing contributed 4.595 of approximately 4.645 total timing
points. Across July 2017 onward, replacing DBC contributed about -0.233
points before costs. This includes both kinds of failed confirmation.
It gives little reason to override the paper DBC entry based on a
portfolio-wide result. Fund concentration was examined after observing
the aggregate results. These are exploratory comparisons.

## Could we have selected gold ahead of time?

Run python -m analysis.leader_session_years. Across 2023 through
December 28, 2026, remove blocks by entry year without joining prices
across gaps. Recompute the GLD mean replacement gain on retained blocks
before scoring timing. These are cumulative gross log percentage points
averaged across 21 overlapping starts, without annualization.

| Entry year removed | GLD timing | Positive starts |
|---|---:|---:|
| None | 17.797 | 19 |
| 2023 | 19.136 | 19 |
| 2024 | 15.822 | 19 |
| 2025 | 7.270 | 16 |
| 2026 | 14.065 | 19 |

For each year from 2023 to 2026, rank funds using only complete blocks
from July 2017 through the preceding year. Choose the highest positive
mean cumulative timing contribution across starts, counting a start with
no within-fund contrast as zero. Apply the SPY substitution only when
that year's chosen fund wins momentum and fails confirmation. Keep all
other original positions. Carry across year boundaries until rebalance.

The procedure chose QQQ all four times. At 10 bp per fill the mean
annualized return gap was -0.196 percentage points against original
momentum and +0.218 against SPY. Only 10 of 21 starts beat SPY.
At 30 bp the gaps fell to -0.285 and -1.676 respectively.
This uses archived adjusted prices and prior closes for decisions.
The research question itself was chosen after seeing these years.
Gold's retrospective result gives insufficient evidence to deploy this
selection procedure.
