# Relative momentum check

On December 23, 2026, DBC led the fixed eight-fund basket over 126 sessions but gained less than SPY over 21 sessions. The research prediction is that SPY beats DBC from the December 24 open through the January 26 close. Score with `python -m analysis.leader_lag_forward` after 16:16 Eastern on January 26, 2027. Both funds use adjusted SIP daily prices and 10 basis points on each side. This comparison shares market exposure with existing studies. It is a single forecast, separate from broker fills.

## Historical sensitivity

Run `python -m analysis.leader_lag`. When the leader gained less than SPY but remained positive over 21 sessions, take the first available next open and hold through the 21st close. Skip overlapping entries. The earlier Yahoo adjusted series and later Alpaca adjusted series have separate warmups.

| Entry sample | Windows | Leader wins | Mean leader minus SPY | Median |
| --- | ---: | ---: | ---: | ---: |
| 2007–2016 | 60 | 27 | −0.347 pp | −0.409 pp |
| July 2017–December 2026 | 57 | 28 | −0.401 pp | −0.354 pp |

Across 21 overlapping rebalance schedules in the later period, switching to SPY on these signals beat the unchanged strategy on 15 schedules at 10 basis points per fill. Exempting DBC from switching still improved 16 schedules. The median cumulative gap against holding SPY was −64.8 percentage points with the full switch rule and −122.03 at 30 basis points. These are differences in cumulative returns over roughly nine years. The schedules reuse the same history. The rule was explored after seeing current conditions and earlier studies, so this is weak evidence for changing the trial.

## DBC at the start of a 63-session trial

Run `python -m analysis.dbc_trial_paths`. Start on the first eligible open
after DBC leads the eight funds over 126 sessions and returns less than
SPY but more than zero over 21. Skip subsequent starts until all 63
sessions have elapsed. Recompute the original choice every 21 sessions
using only prior closes. The alternative holds SPY for the first block,
then follows the same decisions. Both pay 10 basis points per fill, carry
unchanged holdings overnight, and sell at the final close. The first
block is also measured separately through its 21st close.

| Sample | Starts | DBC wins over first 21 | Full strategy wins | Mean gap vs SPY | Without best start | SPY first, mean gap vs SPY |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2007–2016 | 3 | 3 | 1 | +9.434 pp | -2.655 pp | +7.935 pp |
| July 2017–December 2026 | 9 | 6 | 5 | +2.342 pp | +0.364 pp | +0.849 pp |

In the later period the first block averaged +1.255 pp vs SPY, falling
to -0.381 pp without its best start. The worst full strategy drawdown at
daily closes was 21.61% on the path beginning November 1, 2021. These
results weaken the case for switching away from DBC based on the broader
leader sample alone. The original SPY forecast remains on record.

The condition was selected after seeing the current signal. The small
samples span different data feeds and include clustered commodity cycles.
Adjusted open prices approximate entry. This replay omits the paper
account's intraday entry delay, loss stop, quote filters and fill constraints.

### Entry and rotation timing

Run `python -m analysis.dbc_trial_minutes` for the nine recent paths.
Use the same minute after 09:30 New York time at every trade, including
the benchmark entry and both sides of rotations. Preserve prior close
signals and final closes. Scale each archived daily open by the ratio of
the adjusted SIP minute open to its same-download daily open. Skip a
minute scenario if any required trade lacks a price. Unchanged holdings
require no price at rebalance. These are price proxies without quote
checks, fill delays or loss stops.

Eight of ten scenarios were complete for the strategy against SPY.
Minutes 9 and 10 were incomplete. Averaging those eight scenarios within
each path, five of nine paths beat SPY. The mean gap was +2.248 pp and
+0.191 pp without the best path, compared with +2.342 and +0.364 pp at
the open. Including the SPY-first alternative required additional trades,
leaving minutes 5, 6, 8, 13 and 14. The mean gaps on those matched
minutes were +2.248 pp for the strategy and +0.941 pp for SPY first.
These scenarios reuse the same nine paths.

### Quote availability before entry

Run `python -m analysis.dbc_entry_cost` on the eight archived December
14–23 IEX windows. At each whole second use only quotes strictly before
that instant. Require both spreads within 15 bp and both ages within 15
seconds through the assumed check delay. Count attempts finishing outside
the window as unavailable. The 10-second mark alignment rule applies to
valuations. This entry estimate omits separate order checks and fills.

Of 4,800 sample seconds, 4,737 qualified immediately and 4,656 qualified
with five seconds of delay. Each of 87 possible starting offsets per day
found a paired opportunity when retrying every 87 seconds. These offsets
reuse the same quotes. At the first eligible check with five seconds of
delay, mean ask premiums over midpoint were 2.82 bp for DBC and 1.70 bp
for SPY before the separate 10 bp modeled fee. Neither available depth
nor a fill at the observed ask is guaranteed.

### December 24 missed session

The PC was asleep during entry. There were no trial orders. Run
`python -m analysis.missed_window` with the local December 24 preflight
and market data access to reproduce this separate, retrospective estimate.
The preflight recorded DBC before the session. Use the first pair of IEX
asks passing the age and spread screen for each of 87 possible offsets
on an assumed 87-second polling cycle. Reserve five seconds for checks.
Charge 10 bp per buy and mark each position at the last raw SIP minute
close before the scheduled early close. No sale or exit fee is assumed.

Across all offsets, DBC averaged -0.191% and SPY +0.226%. The gap ranged
from -0.497 to -0.352 percentage points. All scenarios reuse one day.
The asks could change before a fill. The estimate omits order sequencing,
additional broker gates and actual worker timing. It never enters trial
equity or the registered 21-session forecast.

### Position sizing by volatility

Run `python -m analysis.volatility_sizing`. At each scheduled rebalance
estimate the sample standard deviation of the previous 21 close-to-close
returns for SPY and the selected fund. Divide SPY volatility by fund
volatility and cap exposure at 100%. Use full exposure for zero fund
volatility. Keep any remainder in cash at zero interest. A cash signal
stays entirely in cash. Trade only the change in holdings at the next
open and charge 10 bp per fill, including final liquidation. The fixed
75% control rebalances to that weight whenever invested.

Median cumulative return and maximum drawdown across 21 starting offsets,
each using complete 21-session blocks, are shown in percent. Each column
has its own median. The overlapping schedules are sensitivity checks.

| Period | Scaled | Original | Fixed 75% | SPY |
| --- | ---: | ---: | ---: | ---: |
| 2007–2016 | 93.02 / -27.81 | 132.09 / -30.49 | 94.37 / -23.60 | 93.94 / -55.19 |
| Jul 2017–Dec 2026 | 114.91 / -28.54 | 111.79 / -36.91 | 81.09 / -28.52 | 235.61 / -33.80 |

Scaling reduced drawdown against the original on every offset. It beat
the original on zero earlier and six later offsets, despite the higher
later median. It trailed SPY on every later offset at both 10 and 30 bp.
The December 24 close produced full DBC exposure. Keep the sizing change
out of the frozen trial. These historical simulations use adjusted prices
and omit intraday execution gates, loss stops and unfilled orders.

### Three-fund comparison

Run `python -m analysis.trio_comparison`. Restrict the same momentum rule
to SPY, QQQ and GLD and compare with equal initial dollars held without
rebalancing. Use the schedules and costs above. At 10 bp per side, the
median cumulative returns for rotation, fixed thirds and SPY respectively
were 133.07%, 121.52% and 93.94% in the earlier period and 161.25%,
269.61% and 235.61% in the later one. QQQ alone beat fixed thirds on all
offsets in both periods. The funds were chosen after inspecting history.

For consecutive complete 63-session blocks starting at the first eligible
date in each sample, fixed thirds beat SPY 19 of 39 and 17 of 37 times.
Median gaps were -0.144 and -0.364 pp. Long-run gains did not translate
to a typical winning quarter.

Run `python -m analysis.trio_forward` for the separate, automatically scored
December 28, 2026 through March 30, 2027 comparison. The registered
hypothesis is that fixed thirds beat SPY. Prices use adjusted SIP first
open through last close with 10 bp per side for both portfolios. Interim
marks assume liquidation and have no verdict. No account or order changes.

The forecast watcher checks for a new completed session after 16:16
New York time. It saves a verified cumulative price snapshot locally in
research_runs/trio-forward. If the PC sleeps, the next check can recover
the latest cumulative comparison. Earlier missed snapshots stay absent.
The original studies retain their January deadline. The three-fund
watcher and its local recovery helper run through April 1, 2027 UTC
unless all results finish earlier.

### Selection sensitivity across 56 portfolios

Run `python -m analysis.trio_selection` for all equal-dollar triples from
the eight-fund universe with 10 bp per fill. Rank median cumulative returns
across the same 21 overlapping schedules. SPY, QQQ and GLD ranked second
in the earlier period and first in the later period. All 11 earlier and
all four later portfolios ahead of SPY held QQQ. The earlier winner
(QQQ, SPY and TLT) ranked tenth later and lagged SPY by 32.19 percentage
points of cumulative return.

A separate rule buys the previous complete 63-session block's top trio
at the next open, liquidating each block at its last close. This drops
the first block of each period. It beat SPY in 17 of 38 earlier blocks
and 12 of 36 later blocks. Median gaps were -0.685 and -1.435 pp.
These shared assets and time spans make the comparisons dependent.

For the existing forward study, each fund's contribution to excess return
is one third of its net return minus one third of SPY's net return.
The SPY sleeve contributes zero. The other two contributions sum to the
original gap without changing the portfolio or its score.

## Can bond and equity momentum time QQQ?

Run `python -m analysis.qqq_timing` with the cached panels. Fit on the earlier
panel through 2016 using disjoint 21-session blocks. Group by whether QQQ beat
SPY and TLT beat IEF over the preceding 63 sessions. Shrink each group by ten
observations at the pooled win rate. Predict QQQ outperformance from entry
open to session 21 close. Hold QQQ above 50% probability and SPY otherwise.
The portfolio carries overnight until the next rebalance open.

Across 21 overlapping start offsets in April 2017 through December 2026,
median cumulative price returns at 10 basis points per side were 362.5%
for switching, 415.6% for QQQ and 252.5% for SPY. At 30 basis points the
figures were 320.5%, 413.5% and 251.1%. Switching lost to QQQ on every
offset. Median Brier loss rose from 0.2451 for the constant forecast to
0.2503 for timing. Only three offsets improved forecast loss. The weakest
bucket barely crossed the decision threshold at 49.95%.

Reject this rule. The offsets share data and earlier research on the same
sample informed the choice of QQQ. These are exploratory comparisons.

## DBC and stock correlation

Run `python -m analysis.dbc_correlation` with the cached panels. Select
nonoverlapping 21-session DBC leadership trades from open to open, then
split them by the sign of daily return correlation with SPY over the prior
63 sessions. Both funds pay 10 basis points per side. The December 24
reading was +0.073, close to zero.

| Period | Prior correlation | DBC wins | Median gap vs SPY | Worst gap |
| --- | --- | ---: | ---: | ---: |
| 2006–2016 | Positive | 10/13 | +3.32 pp | −7.09 pp |
| 2006–2016 | Zero or negative | 1/4 | −6.37 pp | −12.56 pp |
| 2017–2026 | Positive | 10/19 | +0.86 pp | −11.23 pp |
| 2017–2026 | Zero or negative | 5/10 | +0.14 pp | −14.94 pp |

The rank correlation between the prior reading and subsequent excess
return weakened from +0.34 to +0.17. Starting at each of the first 21
eligible signals gave recent positive-group medians from −1.16 to +1.75
percentage points. These samples overlap. With few cases and unstable
results, keep this exploratory measure out of the paper decision.

### Replay with observed worker intervals

Run `python -m analysis.entry_cadence --through 2026-12-26T15:52:32.647268Z`
while the matching worker log is current. Omit the cutoff for updated results.
Of 56 observed checks, one gap between checks exceeded the ten-minute
window. Split at such gaps, then slide a complete ten-minute window by
one minute from the first check in each segment. Round each check down
to a whole second. Cross the 62 overlapping schedules with nine archived
DBC and SPY IEX windows from December 14–24. Reserve five seconds for
submission and enforce age, size, spread and timestamp alignment.

549 scenarios passed on the first check and nine on retry. Median wait
to a qualifying check was 45 seconds and maximum wait was 155 seconds.
These schedules reuse both quotes and off-hours worker intervals.
The analysis excludes the long interruption and cannot estimate uptime,
order acceptance or fill probability. Keep the existing retry cadence.

### Does timing add value?

Run `python -m analysis.timing_attribution` with both cached panels.
For each of 21 starting offsets, use full 21-session blocks from the
next open through the last close. Charge 10 bp per buy and sale,
including final liquidation. Cash earns zero. The table shows median
cumulative percentage returns across overlapping schedules.

| Period | Momentum | SPY | Same mix held | Shifted sequence | Earlier weights held |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2007–2016 | 132.09 | 93.94 | 75.39 | 25.27 | — |
| Jul 2017–Dec 2026 | 111.79 | 235.61 | 204.59 | 127.57 | 150.97 |

The same-mix control buys each asset in proportion to how often the
strategy chose it across that schedule. The shifted control rotates the
entire sequence by every nonzero number of blocks and takes the median.
Each rotation preserves asset counts. Changes at the endpoints can
alter fees. Both controls use hindsight and serve only to diagnose timing.

The earlier-weights control fixes initial weights from daily decisions
in 2007–2016 and holds through each later window. Momentum beat this
control on five of 21 later schedules. Neither beat SPY on any later
schedule. Even without costs, later median momentum growth was 130.46%
versus 236.28% for SPY. Execution improvements alone cannot explain
this gap. The historical sample was examined repeatedly, so these
comparisons remain exploratory. Keep the paper trial as an execution
test and require separate forward evidence for any replacement.

### Learning which funds beat SPY

Run `python -m analysis.relative_learning`. Each fund starts with six
synthetic wins and six losses against SPY. For each completed 21-session
block, compare entry open to final close before costs. Update every fund
after making the prediction. For the trend model split observations by
whether SPY rose over the prior 126 sessions, shrinking the conditional
rate toward the pooled estimate with weight 12. Buy the highest estimated
probability above 55%, otherwise hold SPY. The pooled control ignores trend.

Initialize with nonoverlapping 2007–2016 blocks. Continue learning on the
later panel from July 2017 through December 2026. The portfolio holds
overnight until the next rebalance open. Median cumulative returns and
maximum drawdowns across 21 overlapping schedules at 10 bp per side follow.

| Rule | Return | Drawdown |
| --- | ---: | ---: |
| Trend learner | 354.75% | −35.00% |
| Pooled learner | 381.12% | −35.00% |
| Existing momentum | 111.79% | −36.91% |
| SPY | 235.61% | −33.80% |
| QQQ | 386.03% | −35.00% |

The trend learner beat SPY on all schedules and QQQ on one. It held QQQ
in 1,932 of 2,359 overlapping decisions. The pooled control held QQQ
2,228 times. Trend improved Brier loss in only two schedules, with median
loss 0.24348 versus 0.24269 pooled. The December 24 reading favored QQQ
in 14 schedules and SPY in seven, using each schedule's last completed
training block. These are dependent sensitivity checks on previously
examined data. The QQQ concentration and weaker forecast scores argue
against replacing the frozen trial with this timing rule.

### December 28 missed session

Run `python -m analysis.missed_window 2026-12-24 2026-12-28` with
the original local preflight logs and historical price access. The
December 28 preflight selected DBC. Windows recorded a clock jump spanning
the opening window. The available sleep records did not establish a cause.

Using the same 87 offsets and fee assumptions as December 24, the mean
December 28 mark was −0.322% for DBC and +0.215% for SPY. DBC trailed by
0.537 percentage points on average, with gaps from −0.581 to −0.438.
Each replay assumes a separate initial purchase. Do not compound the two
days or treat either estimate as an executed fill or a 21-session outcome.

### Calibration of the averaged QQQ forecast

Run `python -m analysis.relative_calibration`. Initialize 21 offset models
from 2007–2016, then update one model per completed 21-session block.
At each later open average all 21 probabilities. Compare QQQ with SPY
from that open through the 21st close. The fixed reference is the
initial mean pooled estimate of 57.7812%, including the original
smoothing. No later results update this reference.

Entries ran July 6, 2017 through November 20, 2026. Split the replay
into 21 overlapping schedules with disjoint holding periods inside
each schedule. For predictions from 55% through just below 60%, the
median schedule mean prediction and observed win rate were 58.34%
and 56.70% for trend and 58.42% and 57.14% for pooled. Observed rates
ranged from 51.52% to 65.00% for trend across starting dates.

Across all predictions median Brier loss was 0.24515 for trend,
0.24586 for pooled and 0.24494 for the fixed reference. Trend improved
on the reference in three schedules and pooled in none. Schedules
reuse data and these histories informed earlier research. The December
29 call remains unchanged. A probability above 50% alone provides
little evidence that the models add timing value.

### Do larger forecasts predict larger gains?

Run `python -m analysis.relative_payoffs`. Convert the averaged probability
to an expected 21-session QQQ gap versus SPY using the historical mean
winning and losing gaps. Start with 2007–2016 examples and add each later
outcome only after the final close. Both funds pay 10 bp per side in each
standalone block. The baseline is the expanding mean of completed gaps.
Across the 2,359 overlapping windows, wins averaged +1.964 percentage
points and losses or ties averaged −1.754 points.

Both models always predicted a positive gap. Median root mean square
error across the 21 schedules was 2.399 points for trend, 2.403 for
pooled and 2.404 for the baseline. Median correlation between predicted
and realized gaps was −0.069 for trend and −0.172 for pooled.

As a diagnostic, choose QQQ only when the expected gap exceeds the
expanding baseline, otherwise use SPY. Trend trailed always choosing
QQQ in all 21 schedules by a median 0.207 points per block. Pooled
always selected SPY under this rule. The small differences in forecast
error gave no useful timing advantage. These are arithmetic averages
of standalone trades on previously examined data, not compounded
portfolio returns or independent observations.

### When both probability models disagree with momentum

Run `python -m analysis.relative_disagreement`. On the later panel,
replace a momentum selection with SPY only if both averaged forecasts
put its chance of beating SPY strictly below half. Preserve cash calls.
For a fixed control, make the same substitution whenever the fund's
pooled estimate frozen after 2007–2016 training was below half.

| Rule | Median cumulative return | Median worst drawdown |
| --- | ---: | ---: |
| Momentum | 111.79% | −36.91% |
| Adaptive substitution | 202.79% | −30.73% |
| Fixed substitution | 214.75% | −30.73% |
| SPY | 235.61% | −33.80% |

With 10 bp per fill, adaptive substitution beat momentum on all 21
overlapping schedules, SPY on four, and fixed substitution on none.
At 30 bp those counts were 21, one and zero. The portfolio carries
overnight to the next rebalance open and sells at the final close.

For a separate forecast check, measure each disagreement from entry
open to session 21 close, charging both sides 10 bp per fill. Across
all funds, the original pick's mean gap against SPY was negative for
every schedule. For DBC alone there were 21–26 cases per schedule.
The median schedule win rate was 50%. Mean gaps ranged from −0.401 to
+1.225 percentage points. Removing each schedule's best DBC result
changed the median of those means from +0.424 to −0.459 points.
These overlapping historical comparisons provide weak evidence for
overriding the December 29 DBC selection. No trial rule changed.

### Sequential quote replay through December 28

Run `python -m analysis.entry_cadence --include-dec28 --through 2026-12-29T08:23:30.370496Z`
with the matching local paper log and IEX quote archives. Cross 65
overlapping ten-minute windows derived from 53 overnight worker checks
with ten historical sessions from December 14 through 28. Preserve a
five-second age and dispatch allowance. The first paired screen passed
on the first attempt in 643 of 650 combinations and on retry in seven.
Median wait was 46 seconds and the maximum was 145.

After the first passing pair, screen SPY again at a fixed delay. If it
fails, check only SPY at subsequent observed offsets. At delays of 5,
30 and 90 seconds, respectively 8, 1 and 0 combinations needed another
check. All found an eligible control quote before the cutoff. These
overlapping replays assume the worker is awake throughout and the first
submission succeeded. They do not simulate broker acceptance, changes
in processing load during trading hours, or actual fill prices.

### IEX versus consolidated quotes

Run `python -m analysis.entry_feeds` against the seven original paired
archives for December 14?22, 2026. At each second from 09:35 through
09:44:59 Eastern, apply the trial age, spread and timestamp difference
limits independently to each feed. Use only quotes before that second.
Of 4,200 samples, 4,097 passed on both, 101 on SIP alone, one on IEX
alone and one on neither.

For each common second compute 10,000 times (IEX ask divided by SIP ask
minus one) per symbol. Subtract SPY's premium from DBC's. The signed
mean was -1.055 basis points, with negative daily means on all seven
days. The 95th percentile of absolute differences was 6.854 bp and the
maximum was 10.050 bp. Repeating the calculation at midpoints produced
a signed mean of -0.356 bp and an absolute 95th percentile of 4.427 bp.
Quotes can have different timestamps even at the same sampling boundary.
These dependent observations cannot establish execution quality or an
advantage from changing feeds. Keep the actual paper fill comparison.
