# How often did the selector win over a paper-length trial?

The [21-vote rule](selector_votes.md) beat SPY across all 21 long-run schedules at 0.10% per fill. Over the shorter 63-session trial horizon it frequently lagged. It also tied QQQ in over half of both samples.

| History | Reference | Ahead | Tied | Behind | Median gap | Worst gap |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Feb 2008 to Dec 2016 | SPY | 54.3% | 8.4% | 37.3% | +0.54 pp | -47.67 pp |
| Feb 2008 to Dec 2016 | QQQ | 18.3% | 54.6% | 27.1% | 0.00 pp | -48.73 pp |
| Aug 2018 to Dec 2026 | SPY | 58.1% | 1.3% | 40.6% | +0.77 pp | -22.79 pp |
| Aug 2018 to Dec 2026 | QQQ | 23.3% | 52.3% | 24.4% | 0.00 pp | -34.01 pp |

The selector beat both passive funds in 12.5% of earlier windows and 18.3% of recent windows. Across 63 different starting offsets with nonoverlapping trials within each offset, recent SPY win rates ranged from 43.8% to 72.7%. Tripling fill costs reduced the recent pooled SPY win rate to 56.4%.

## Losses during the trial

Starting with $100, the strategy closed at or below $75 at least once in 26 of 2,184 earlier windows and 13 of 2,049 recent windows. Lowest closing values were $56.26 and $71.53. The worst final returns were -41.14% and -21.85%. A recovery before the last day can conceal a threshold crossing.

These counts describe overlapping windows, so a single selloff can appear many times. The replay tracks closing values before hypothetical exit costs and continues after threshold crossings to measure unrestrained performance. Actual paper monitoring uses broker marks and can stop earlier. The model does not simulate intraday stops or spreads.

Run python -m analysis.selector_horizon with the local price archives. Each window starts flat, selects from prior closes at the next open, rebalances every 21 sessions and liquidates at the 63rd close. Both passive funds pay the same per-fill costs. Results are exploratory and do not change orders.

## How much does winning depend on QQQ?

The selector beat SPY much less often in trials where SPY finished ahead of QQQ. The benchmark leader is only known after the trial ends. This measures sensitivity to market leadership and cannot guide entry.

| History | Cost per fill | Leader | Median trials | Beat SPY, median (range) | Mean gap vs SPY | Mean gap vs QQQ |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| 2018 to 2026 | 0.10% | SPY | 13 | 30.0% (14.3 to 45.5%) | +1.12 pp | +4.05 pp |
| 2018 to 2026 | 0.10% | QQQ | 20 | 77.3% (66.7 to 94.1%) | +1.56 pp | -2.36 pp |
| 2018 to 2026 | 0.30% | SPY | 13 | 27.3% (12.5 to 43.8%) | +1.01 pp | +3.93 pp |
| 2018 to 2026 | 0.30% | QQQ | 20 | 76.2% (63.6 to 90.0%) | +1.34 pp | -2.54 pp |
| 2008 to 2016 | 0.10% | SPY | 12 | 10.0% (0 to 23.1%) | -0.38 pp | +2.21 pp |
| 2008 to 2016 | 0.10% | QQQ | 23 | 77.3% (65.2 to 82.6%) | +1.84 pp | -1.50 pp |

Run python -m analysis.selector_leadership with the local price archives. Within each of 63 starting offsets, take disjoint 63-session trials and group by the higher passive return, excluding benchmark ties. Compute the fraction strictly beating SPY and average return differences per group, then take medians across offsets. Different offsets reuse dates. Ranges measure starting-date sensitivity, not statistical confidence.

In recent SPY-led trials the typical schedule had a positive average gap despite winning less than half the time. The average gap ranged from -0.77 to +2.15 percentage points at 0.10% per fill. A few large wins can dominate the result. Keep QQQ alongside SPY in forward comparisons.

## Can the last month identify when to switch?

Keep the original selector. At each rebalance we tested replacing a QQQ holding with SPY if QQQ had lagged over the previous 21 sessions. After seeing the result we also tested switching after a lead. Both use the 22 closes strictly before the order. Ties leave the selection unchanged.

| History | Cost per fill | Switch after | Original beat SPY | Variant beat SPY | Mean change in affected trials | Positive schedules out of 63 |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| 2008 to 2016 | 0.10% | Lag | 54.3% | 41.3% | -0.41 pp | 1 |
| 2008 to 2016 | 0.10% | Lead | 54.3% | 43.2% | -0.49 pp | 3 |
| 2018 to 2026 | 0.10% | Lag | 58.1% | 45.6% | -0.97 pp | 0 |
| 2018 to 2026 | 0.10% | Lead | 58.1% | 51.3% | -0.62 pp | 0 |
| 2018 to 2026 | 0.30% | Lag | 56.4% | 41.3% | -1.31 pp | 0 |
| 2018 to 2026 | 0.30% | Lead | 56.4% | 44.1% | -0.96 pp | 0 |

Win rates use all overlapping 63-session trials. Moving into SPY can create a tie. The final column counts starting offsets where the switch improved mean return relative to the original across disjoint trials. The offsets share data. Both variants reduced average returns across every recent schedule, even at the lower cost.

QQQ led by 3.85 percentage points over the 21 sessions ending December 28, 2026. Only the exploratory reverse rule would change the QQQ forecast. Neither rule affects paper orders. Reproduce with python -m analysis.selector_switch.

## Can multiple markets predict a change in leadership?

The combined forecast fell short of the trailing average in both archives. Keep it out of paper orders.

At each open, fit ridge regression to the preceding 36 disjoint 21-session QQQ minus SPY returns, each measured from open to final close. Inputs use only earlier closes. They include the fraction of SPY, QQQ, EFA and EEM with positive monthly returns (a coarse equity breadth proxy), the difference between 21- and 63-session SPY daily log-return volatility, and the monthly return gaps for TLT versus IEF and QQQ versus SPY. Standardize using training data and penalize squared coefficients by the sample size. The intercept is unpenalized.

| History | Forecast error | Trailing mean error | Trials | Original beat SPY | Modified beat SPY | Mean change when modified |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Apr 2010 to Dec 2016 | 1.88 pp | 1.81 pp | 1,636 | 48.3% | 44.9% | -1.98 pp |
| Oct 2020 to Dec 2026 | 2.70 pp | 2.65 pp | 1,501 | 51.7% | 48.9% | -0.82 pp |

Error is root mean squared error across all complete 21-session forecasts. The trading test replaces QQQ with SPY only when predicted QQQ underperformance exceeds twice the per-fill cost. At 0.10% per fill, this changed 158 earlier and 258 recent trials. At 0.30%, only 27 recent trials changed and their average return fell by 1.19 percentage points.

These 63-session trials overlap and start later than the full selector study because the model needs training history. Compare only the matched rows above. Run python -m analysis.selector_macro with the local archives.

## Does trading five minutes after the open change the comparison?

The selector beat SPY in 17 of 33 disjoint trials and QQQ in 7 of 33. No win classification changed at any matched minute from 9:35 through 9:44 Eastern. These trials run backward in 63-session blocks from December 28, 2026 to September 19, 2018. This is one starting schedule. Its 51.5% SPY win rate differs from the 58.1% across overlapping windows.

| Trades moved to 9:35 | Benchmark | Mean gap change | Median absolute change | Largest absolute change |
| --- | --- | ---: | ---: | ---: |
| First entry | SPY | -3.04 bp | 9.60 bp | 44.96 bp |
| First entry | QQQ | +0.23 bp | 0.00 bp | 39.67 bp |
| Entry and switches | SPY | -4.44 bp | 10.42 bp | 44.96 bp |
| Entry and switches | QQQ | -1.17 bp | 0.00 bp | 39.67 bp |

Run python -m analysis.selector_entry and repeat with --rotations. Each scenario uses the same minute for all affected trades including benchmark entry. Apply the ratio of the adjusted SIP minute open to the daily open, keeping votes and final closing prices fixed. Both sides of each switch pay 0.10% per fill. A basis point is 0.01 percentage point.

The rotation replay had 32 complete trials at 9:38 and 9:44, and 33 elsewhere. Missing bars exclude that trial from both sides of that minute comparison. Minute opens are trade prices and omit actual spreads, delayed fills and rejected orders. Across all tested minutes the largest absolute change against SPY was 1.16 percentage points at 9:42 with switches included.

## Historical bid and ask replay

All 78 checkpoints across the same 33 disjoint trials had qualifying historical SIP quotes. Buy at the ask and sell at the bid five minutes after opening for entries and switches. Liquidate five seconds before the scheduled final close. Charge an additional 0.10% per fill to every strategy.

| Benchmark | Ahead | Tied | Behind | Mean gap | Median gap | Change in mean gap from daily bars |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SPY | 17 | 1 | 15 | +0.73 pp | +0.26 pp | -0.059 pp |
| QQQ | 7 | 17 | 9 | -0.33 pp | 0.00 pp | -0.020 pp |

For the selector alone, replacing midpoint trades with bid and ask trades reduced terminal returns by 1.22 basis points on average, with a maximum reduction of 5.48 basis points. The comparison with daily bars also includes changes in trade times and the benchmark's own execution prices.

Run python -m analysis.selector_quotes then python -m analysis.selector_quote_results. Each checkpoint uses the last quote strictly before the target, at most 15 seconds old with positive sizes, at most 15 basis points of spread and at most 10 seconds between timestamps across funds. Missing checkpoints exclude the entire affected trial. Scale raw quotes by the ratio of adjusted to raw daily open and check agreement with the closing adjustment.

These simulated fills assume immediate execution at displayed prices. Paper routing, order latency, rejection, intraday stops and account constraints can change outcomes. The single starting schedule and retrospective model selection limit inference.

## How dependent was the average on one trial?

The selector gained 23.06 percentage points against SPY from March 22 to June 21, 2022. Excluding this trial reduced the mean gap from +0.733 to +0.035 percentage points. Excluding the worst trial instead raised it to +1.313. The strongest four consecutive trials ran from March 27, 2025 through March 27, 2026. Excluding those four alone left +0.045 percentage points.

The dashboard shows the individual trials and lets you switch the reference to QQQ. Each exclusion uses hindsight and leaves all other forecasts unchanged. The small remaining average after removing the strongest trial makes the full-sample estimate a weak basis for promoting the selector. Run python -m analysis.selector_sensitivity after collecting the historical quotes.

## When did the selector add value over momentum?

The strongest trial against SPY came from holding DBC throughout March 22 to June 21, 2022. Momentum did exactly the same. Both also made identical choices during the strongest four consecutive trials, mostly holding GLD. During the weakest trial beginning March 30, 2026, both started in DBC. The selector switched to QQQ on May 29, finishing 17.84 percentage points behind SPY while momentum stayed in DBC and finished 25.91 points behind.

Adding momentum's trades required more historical quotes. Of 33 disjoint trials, 30 had complete synchronized prices for both strategies. The other three had an invalid QQQ market on November 16, 2018, a missing DBC quote on June 22, 2021, or excessive timestamp separation on October 28, 2026. Excluding these changes the sample.

| Decisions | Trials | Mean selector gap vs SPY | Mean momentum gap vs SPY |
| --- | ---: | ---: | ---: |
| Same holdings throughout | 13 | +2.94 pp | +2.94 pp |
| At least one different holding | 17 | -0.44 pp | -4.06 pp |
| All matched | 30 | +1.02 pp | -1.02 pp |

In the 17 differing trials the selector beat momentum 11 times, but beat SPY only eight times. Momentum beat SPY five times. Removing the largest improvement over momentum (the trial starting March 23, 2020) reduces the selector's mean advantage over momentum from 3.62 to 1.37 percentage points. The grouping uses all three decisions and is only known after the last rebalance.

Run python -m analysis.selector_increment then python -m analysis.selector_increment_results after the selector quote replay. Both simulations use identical bid and ask observations for shared trades. This compares the paper rule under simulated execution and does not measure actual paper fills.

## First usable minute after a failed opening check

The fixed-time result above stays unchanged. A separate replay retries every minute through 9:44 Eastern after a failed 9:35 check. Every affected fund is repriced together at the first qualifying minute. Closing checks never retry. This tests one possible polling schedule, independent of actual worker timing.

On June 22, 2021 and October 28, 2026 the first retry passed at 9:36. On November 16, 2018 QQQ failed the market validity check at every minute sampled. Exclude that trial. No price is carried forward from a failed check.

| Matched trials | Selector vs SPY | Momentum vs SPY | Selector beat SPY | Momentum beat SPY |
| --- | ---: | ---: | ---: | ---: |
| All 32 | +0.79 pp | -1.58 pp | 17 | 13 |
| 19 with different holdings | -0.68 pp | -4.68 pp | 9 | 5 |

Gaps are mean 63-session return differences. The selector beat momentum in 13 of 19 differing trials. The same funds were held throughout the other 13 trials. Sample composition affects these estimates, so the difference from the fixed-time replay cannot be attributed solely to the one-minute delay.

Run python -m analysis.selector_retry after collecting the selector and momentum quotes. The retry cache is separate from both original archives.

## Prospective premarket check for Dec 29

The original QQQ selection and the DBC paper strategy remain unchanged. In a separate simulation through Jan 28, use SPY if the upper bound of QQQ's relative move against SPY is below zero at 09:09 Eastern on Dec 29. Keep QQQ otherwise. Require a qualifying pair received before the open. If missing, leave the test unscored. Use the daily simulation's synchronized entry and exit prices, costs and price returns. The primary comparison is the last scheduled session. Earlier cumulative marks share the same entry.

The rule follows an exploratory review of 32 disjoint historical starts, skipping the first start because its previous closing quote was outside the archive. Compare each prior closing quote five seconds before the bell with the quote 21 minutes before opening. Classify as ahead or behind only if the range using both sides of the spreads excludes zero. Measure adjusted QQQ minus SPY from the ask five minutes after opening to the bid five seconds before the 21st close with 0.10% costs each way.

| QQQ at 09:09 | All starts | Wins | Mean gap | Selector chose QQQ | Wins in subset | Subset mean gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ahead | 15 | 11 | +0.03 pp | 12 | 9 | +0.10 pp |
| Behind | 13 | 5 | -0.74 pp | 7 | 1 | -1.83 pp |
| Overlapping spreads | 4 | 3 | +1.98 pp | 2 | 2 | +2.63 pp |

In the seven lagging QQQ selections, dropping one trial at a time left mean gaps from -2.39 to -0.89 pp. Small samples, repeated exploration and a single start schedule limit inference. The historical premarket comparison uses raw overnight prices, which can include distribution effects. Run python -m analysis.selector_premarket after the quote replay. The dashboard reads the fixed premarket receipt and daily observations without submitting trades.

### Did the pattern repeat on separate dates?

No. The 09:09 rule failed to repeat in the remaining two 21-session blocks of each of the same 32 historical trials. For each block use its own previously computed selector holding, the preceding session's final quote five seconds before close, the 09:09 observation, the 09:35 entry ask and the 21st closing bid five seconds before close. The return windows are disjoint, but the periods share market conditions and trailing vote inputs. These are additional historical checks on an already studied archive.

| QQQ at 09:09 | Additional starts | QQQ beat SPY | Selector chose QQQ | Wins in subset | Mean gap in subset |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ahead | 42 | 22 | 26 | 14 | +0.41 pp |
| Behind | 20 | 13 | 11 | 7 | +0.54 pp |
| Overlapping spreads | 1 | 0 | 1 | 0 | -1.13 pp |
| Missing signal | 1 | 0 | 0 | — | — |

Switching to SPY in the 11 affected cases would have reduced average return in those cases by 0.54 percentage points. Removing any single case left QQQ ahead on average by 0.19 to 0.98 points. Keep the registered Dec 29 simulation for prospective measurement only. Run python -m analysis.selector_replication after the original premarket replay.
