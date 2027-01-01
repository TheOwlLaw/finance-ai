# Public headline research

Run these read-only checks from the project root with the package installed and the local archives available.

- `python -m analysis.news_receipts research_runs/news-only/headline-timing.sqlite3` compares first receipts. Positive minutes mean the separate collector saw a headline earlier. The continuous sample restarts after ten minutes without a successful poll for that query. It checks only the separate collector. Main trader downtime can still affect the result. One-sided observations may change with the next poll.
- `python -m analysis.policy_clusters` groups reports of a farm bill signing and a China trade truce extension. It prints the first eligible UTC receipt and number of distinct URLs in each fixed 24-hour window. Only first-version RSS headlines received within six hours of their stated publication time qualify. Syndicated URLs can share a source.

The wording rules were developed on December 23, 2026 after reading that day's archive. Those matches are development examples. A cluster measures reporting activity, cannot confirm the underlying event and does not change orders. To evaluate a future forecast, record its direction, instrument, benchmark, entry and exit before observing returns. Use the time the information was actually available.

## December 24 exploratory forecast

Two reports of an extended China trade truce first reached the main archive at 23:20 UTC and 23:23 UTC on December 23. Hypothesis for December 24 only: continued buying of China exposure after the US open will put FXI ahead of SPY from open to close by more than 0.10 percentage points. The hurdle is an assumed 5 basis points per side for FXI against a frictionless benchmark. Overnight moves are excluded. An announcement already reflected in opening prices may produce no intraday advantage.

Run `python -m analysis.truce_forecast` after the scheduled close plus 16 minutes. This compares daily bar prices, without assuming executable fills. It is a single research prediction selected after seeing the headlines. It does not modify the DBC trial or establish a repeatable effect.

## Analyst target timing

Run `python -m analysis.target_delay` to replay previously scored price-target reports. Each scenario assumes the same entry minute for every stock and SPY, five through fourteen minutes after the scheduled open. Alpaca SIP adjusted minute opens are price proxies. Actual orders can experience spreads, delays and partial fills. The exit stays at the original adjusted daily close. Costs are ten basis points per side on stocks and zero on SPY. All cohorts measure long stock returns, including cuts.

The report weights stocks equally within each complete day and weights those days equally. Its ten timing scenarios reuse the same sessions. They do not multiply the sample size. A missing minute or changed daily price stops the replay. Pending groups are listed separately. Results are saved locally under `research_runs/target-delay/`.

As of December 23, 2026, delayed increases averaged +1.26 percentage points over SPY at the open and +0.85 across the entry window. December 21 averaged -0.28 and December 23 averaged +1.98. This retrospective sensitivity check uses only two days and does not authorize trading.

## Rejected event signals

Run `python -m analysis.stale_shadow` to inspect one-hour hypothetical calls rejected on freshness. This reads the local ledger without modifying it. Keep one copy per event, symbol, side and recording time. Require the entire thesis to fit in a regular session and skip overlapping calls on each symbol. Use the next minute's open through the last complete minute before expiry, with 59 aligned adjusted SIP bars on both sides. The direction-adjusted gap versus SPY subtracts a hypothetical 20 bp round trip on the stock. This omits borrow costs and does not simulate fills.

On December 23, 2026 the event archive held 20,856 abstentions and no directional calls eligible for calibration. Separate shadow records included 15 freshness rejections. Six were duplicates, seven extended outside regular hours and one overlapped. The remaining December 22 AMD sell idea had a signed gap of −1.06 percentage points before costs and −1.26 after costs. This single retrospective example cannot measure model accuracy or justify changing eligibility.

## Late analyst revisions for December 24, 2026

Registered after examining December 23 headlines and before the next open. The exploratory prediction is that COST, DIS and WMT in equal starting dollars beat gross SPY on December 24 from adjusted SIP daily open to close after charging 10 basis points per stock fill. All three prices and SPY are required. The recorded input fingerprint must match before scoring. Run `python -m analysis.late_targets` to check or `python -m analysis.forecast_watch` to archive due results.

Selection uses the first archived version of each single-issuer report created during the UTC day December 23 and observed by midnight UTC more than six hours after publication. Require a named issuer and an explicit upward target revision with two dollar amounts. Count each issuer once. The window was selected after viewing this batch. These stories arrived together and the three names constitute a single session-level observation. This does not relax the existing six-hour research rule or submit orders.

### Forward replication

The next 21 scheduled US equity sessions after December 24 are fixed in `analysis/late_target_calendar.json`. For each entry session, use the preceding exchange session's UTC calendar day, including on holiday weekends. At midnight UTC after that prior session, freeze the information cutoff. Apply the same first-version numeric increase rule and six-to-24-hour delay to the 22 issuers. The registration process must run before 15 minutes ahead of the open. It saves the first eligible basket, including empty baskets. No late registrations.

Run `python -m analysis.forecast_watch --watch` locally. The scorer checks every five minutes. Starting 16 minutes after each close, it verifies the calendar and requires complete adjusted SIP data for the basket and SPY. A failed lookup remains unresolved until a successful retry. The dashboard weights all priced basket days equally, excludes the December 24 development example, and shows unpriced days separately. A missed registration differs from no matches in the archive. Collection downtime can cause empty baskets, so no match does not prove there was no relevant news. This study submits no orders.

### Local scorer recovery

The existing Windows sign-in watchdog checks for the forecast process. When absent, it launches one scoring pass at most once per five minutes until April 2, 2027 at 00:00 UTC. The last fallback output is in `logs/forecast-recovery.log` and `logs/forecast-recovery.err.log`. A detected process indicates presence only. Check the scoring log for successful completion. Recovery requires a signed-in, awake PC and cannot recreate missed pre-open registrations. No sleep settings or order permissions change. Run `scripts/test-forecast-recovery.ps1` to exercise the fallback with simulated processes.

### Checking whether late news reflects collection delays

Use **Control center → Check news delays** or run
`python -m analysis.news_reconciliation 2026-12-23` from the project root.
The first query saves a private snapshot for that UTC day and watchlist.
The report compares provider IDs with first local captures. A capture exactly
six hours after publication counts in the earlier group. Updated versions
crossing midnight are excluded. Later provider history cannot prove what was
available in real time. No recovered stories enter the forecast ledger.

On December 23, 2026 UTC, 8 of 26 stories arrived within six hours and
18 arrived later that day, including all three qualifying numeric target
increases. On December 21, 34 of 36 arrived after midnight and two were
absent at review. Treat late signals as potentially affected by local downtime.

A replay using the December 21 and 22 snapshot records updated before
15:02 UTC on December 22 placed both missing stories on page two. The
first page ended at 02:01:46 UTC on December 21, matching the local batch.
The collector now follows pages up to a 72-hour age boundary, still capped
at three pages. The replay used placeholder URLs and a temporary archive.
It captured all 52 records and marked zero timely. This reconstructs the
pagination issue without asserting what the provider served at that time.
The six-hour research eligibility limit remains unchanged.

### Sector comparison for late target increases

Under the 21-session follow-up, **Update sector prices** fetches missing
sector bars for scored days only. Each stock is matched to the sector fund
in the existing headline study. The initial basket therefore weights XLP
twice and XLC once. Stock costs are included once. Both benchmark returns
use the open and close without costs. Only complete follow-up days enter
the equal-day average. The December 24 discovery basket is shown separately.
This is descriptive attribution. Sector funds can hold the selected stocks.

The forecast watcher automatically requests missing sector prices after
primary scoring and retries on subsequent cycles while the PC is awake.
The last scheduled close is January 27, 2027. Automatic recovery for these
forecasts continues through February 3 UTC to allow for downtime or delayed
prices. Missed pre-open calls stay missed. The dashboard button remains
available for manual sector retries. The three-fund study continues separately
in the same process until completion or April 2 at 00:00 UTC.

### Entry timing and sector exposure

The December 23 replay of delayed target increases compared KO and MA
on December 21 and AMD on December 23. At each of the same ten entry
minutes, match each stock to its fund (XLP, XLF and XLK respectively).
Sector funds use zero modeled costs like SPY. Equal-weight stocks inside
each session, then equal-weight sessions. The ten minutes are scenarios,
not ten independent observations.

| Session | Mean gap vs SPY (pp) | Mean gap vs sectors (pp) |
| --- | ---: | ---: |
| Dec 21 | -0.282 | -0.097 |
| Dec 23 | +1.982 | +1.234 |
| Two-day mean | +0.850 | +0.569 |

The weakest fixed entry minute averaged +0.329 pp vs sectors over both
days. Removing AMD leaves one losing session. This tiny retrospective
sample gives no basis for changing paper orders or selecting a minute.
These are previously scored headline calls, separate from the new study
of news received more than six hours late.

### Historical check across 25 sessions

Run the historical screen in docs/research.md first. Then run
`python -m analysis.target_screen_window` with the original local news
snapshot. This exploratory replay uses 1,380 provider records from
November 1 through December 10, 2026 UTC. It assumes six hours to receive
a story plus a 15-minute preparation buffer and excludes later revisions.
Historical timestamps cannot prove actual availability. Adjusted daily
and minute prices were retrieved together on December 23. Adjustments can
differ slightly from earlier downloads. The ten scenarios use the same
weights, entry minutes, costs and exit convention described above.

| Long position after | Calls | Days | vs SPY (pp) | vs sector (pp) | vs SPY excluding best day (pp) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Increase | 39 | 22 | -0.237 | -0.213 | -0.314 |
| Cut | 14 | 11 | +0.380 | +0.286 | +0.026 |

Eight days include both directions. Increases beat SPY on 9 of 22 days
and trailed even at the best fixed entry minute (-0.154 pp). Cuts beat
SPY on 6 of 11 days. Without their strongest sector-relative day, cuts
trailed sectors by 0.068 pp. Neither finding warrants a trading rule.
The screen differs from the prospective late-news basket in timing and
eligibility and must remain outside its score.

### Earlier replication and trading costs

Run `python -m analysis.target_screen_window --earlier` for September and
October 2026. The December 23 retrieval returned 1,978 records. Two calls
first eligible in November were excluded to keep trading dates disjoint.
The same ten entry scenarios, stock costs and session weights apply.
The earlier period was selected after inspecting the later one. Both are
retrospective and use the same issuer list.

| Period | Long after | Calls | Days | Gross vs SPY (pp) | Net vs SPY (pp) | Net vs sectors (pp) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Sep–Oct | Cut | 12 | 10 | -0.032 | -0.232 | -0.252 |
| Nov–Dec | Cut | 14 | 11 | +0.579 | +0.380 | +0.286 |
| Sep–Oct | Increase | 35 | 18 | +0.006 | -0.194 | -0.317 |
| Nov–Dec | Increase | 39 | 22 | -0.038 | -0.237 | -0.213 |

Buying after cuts beat SPY on only three of ten earlier sessions after
costs. Every fixed entry minute had negative mean net excess in that
period. The rebound failed to replicate. For increases, gross performance
was close to SPY in both periods, so most of the net deficit came from
modeled costs. Neither result supports reversing the trade direction.

### Nvidia after the second close

Run `python -m analysis.chip_calibration` with the local two-session archive.
For each of five schedule offsets, use disjoint five-session blocks from
2017 through December 21, 2026. Score blocks beginning in 2023 or later,
updating only after each outcome. These years have been examined in prior
research. They are a chronological replay with overlapping schedules.

Compare the historical rate with the 40 nearest two-day leads over SOXX
and SPY by squared distance. Add one success and one failure to each
frequency estimate. A third comparison applies every earlier three-day
close-to-close move to the observed two-day wealth, including the overnight
gap. Lower Brier scores indicate smaller probability errors.

On offset zero (199 scored blocks), predicting a five-day finish behind
both funds scored 0.21974 for the historical rate, 0.18418 for neighbors
and 0.17146 for carrying the observed lead. Carrying the lead beat neighbors
on four of five schedules. For a fresh trade from the third open through
the fifth close, the neighbor model lost to the historical rate on all
five schedules. Keep the model out of trade selection. The original
December 23 forecast remains fixed.

### Delayed official purchase reports

Run `python -m analysis.purchase_delay` against the local archive. For
December 16–23, 2026 UTC, the secondary news matcher returned 17 purchase
headlines with tickers. All arrived over six hours after publication.
The replay uses the first matching headline per URL and excludes repeats
of each ticker within seven days of its last included receipt. These are
unverified headline claims. No public filing or ownership is assumed.

Allow 15 minutes after local receipt before the next eligible open.
Equal-weight the stocks and measure adjusted SIP open to close, charging
10 bp per side on stocks and zero on SPY. Require prices for all names.
Weight the three sessions equally.

| Session | Stocks | Gap vs SPY (pp) |
| --- | ---: | ---: |
| December 17 | 3 | -0.558 |
| December 23 | 8 | +2.061 |
| December 24 | 4 | -0.830 |

The +0.224 pp mean drops to -0.694 pp without December 23. Several
headlines came from the same buyer and collection batch. This exploratory
replay cannot establish a repeatable edge or justify loosening the
six-hour rule. It writes no forward scores or paper orders.

#### Sensitivity to earlier receipt

The same replay also models receipt at publication, one hour later and six
hours later. All three assumptions moved 14 of the 15 stocks to the same
earlier opens. Keep the 15-minute preparation time, original stock list,
repeat exclusions and receipt-day weights fixed. Each stock uses SPY from
its own modeled trading date. A split batch retains its original total weight.

The hypothetical earlier entries averaged -0.325 pp against SPY, compared
with +0.224 pp using local receipt. Earlier entry helped two batches but
reduced the December 23 batch result by 2.670 pp. Dropping one batch at a
time changed the earlier-entry advantage from -1.144 to +0.511 pp.
Published time does not establish accessibility. Using the eventual
headline list is retrospective and cannot measure how a faster feed would
select stocks in real time. This sample supports no timing change.

#### Concentration by reported buyer

The December 16–23 replay also gives each distinct reported buyer name
equal weight within a session, then divides that weight among its tickers.
The original seven-day ticker exclusion runs first. Names come from
headlines and do not establish identity or ownership.

On December 23 one name had seven stocks and the other had only ANT.
Equal buyer weights therefore increased ANT from 12.5% to 50% of that
basket. The three-session mean gap against SPY rose from +0.224 to
+1.072 percentage points after costs, with just one winning day.
Omitting ANT and reweighting the remaining names reduced the mean to
−0.019 points. Omitting December 23 reduced it to −0.650 points.
The result depends on one stock and provides insufficient evidence
to adopt this weighting or expand the six-hour collection window.

#### Search coverage comparison

Run `python -m analysis.purchase_search` for a read-only comparison of two
Google News RSS queries over seven days. Both use the same publication
cutoff and 75-result limit. Each local snapshot preserves actual retrieval
times under `research_runs/purchase-search`. The production RSS purchase
fallback uses a shorter one-day window. This comparison measures search
coverage only and cannot reconstruct earlier availability.

On December 26, 2026 the general query matched six titles among 25 results.
The MarketBeat query matched five among 75. Four titles overlapped.
One additional title referring to DXCM was absent from the local purchase
archive and already over six hours old. Exact normalized title matches
cannot resolve rewrites or verify a filing. Keep the existing forward
intake unchanged pending evidence of timely incremental coverage.

The local Windows forecast watcher saves one successful pair per UTC hour
through January 27, 2027 while running. Failed requests can retry on the
next cycle. Sleep and downtime leave gaps. Run
`python -m analysis.purchase_search --summary` to count first receipts
by normalized title and publication time. Reports first seen after six
hours count as late. Earlier receipts found in the same poll count as ties.
A title seen by one search alone can move into the first-seen category
when the other search catches up. The initial snapshot includes older
headlines. These counts measure observed search coverage, not vendor
indexing speed. They never register forecasts or submit orders.

## Does an initial reaction continue after receipt?

From December 16 through 24, 2026, 22 first versions of ticker-tagged
articles reached the collector within 15 minutes of publication.
This count excludes three locally captured ownership filings that arrived
after hours and were included in the original receipt count. Ten
single-ticker observations qualified over four sessions after excluding
off-hours receipts, incomplete remaining sessions and repeat ticker-days.
A tag does not guarantee that the company was the subject.

Start at the next full minute after receipt. Measure the first five
minutes of stock return minus SPY, allow one minute for a decision,
then measure the next 30 minutes in the initial relative direction.
Zero initial gaps score zero. Use adjusted SIP minute opens throughout.
Compare to the same ticker and time from the previous five sessions,
recomputing direction each time. Controls can include unrelated news.

| December date | Tickers | Signed gap (pp) | Matched average (pp) |
| --- | ---: | ---: | ---: |
| 16 | 4 | +0.003 | -0.017 |
| 17 | 1 | -0.184 | +0.089 |
| 18 | 4 | -0.107 | +0.018 |
| 23 | 1 | -0.115 | -0.021 |
| Equal-day mean | | -0.101 | +0.017 |

Run python -m analysis.news_continuation using the local tagged archive
and SIP access. These are retrospective relative moves before costs.
Extending the archive check through December 28 added no eligible
observations. December 28 had no recorded vendor receipts. A missing
receipt does not establish that no articles were published.
The equal-day gap against matched sessions was -0.118 percentage points.
Dropping one entire event session at a time left gaps of -0.164, -0.066,
-0.115 and -0.126 points in date order. These overlapping samples test
sensitivity to individual dates and provide no independent validation.
Neither a continuation nor a reversal trade is justified by four days.

## Was the collector polling before the deadline?

Run python -m analysis.tagged_polling for a read-only check of first
vendor receipts against successful, nonempty ticker-news responses.
It reads both historical and current worker log names. Local ownership
and financing records are excluded. Each deadline starts at publication.

At 07:27 UTC on December 29 the archive contained 342 vendor articles.
Of these, 22 arrived within 15 minutes, 50 had deadlines before the first
available poll, 269 had no successful nonempty response recorded during
the window and one arrived late despite partial coverage. None arrived
late with a response in every five-minute segment. At six hours 154 were
timely, 42 predated the logs and 146 had no recorded response in time.

Missing logs, watchlist changes and paging can affect coverage. A response
timestamp does not prove that a specific article was indexed. Keep the
original 15-minute deadline for the continuation diagnostic.

### Regular-session coverage

Run `python -m analysis.news_sessions` with the local archive and broker
calendar. From December 16 through 28 only 389 of 2,940 regular-session
minute starts (13.2%) had a successful nonempty news response logged
within the following 15 minutes and before the close. This measures
opportunities to receive news, independent of article counts.

On December 21, 24 and 28 there were zero such responses during trading.
The archive later showed 15, 3 and 6 distinct vendor articles respectively
published during those sessions, all first recorded after the close.
Do not backdate them into the trading simulation. These counts can miss
articles that were never collected. The logs cannot distinguish sleep,
network issues and missing records. The earlier continuation results
represent a small subset of market hours.

## Independent minute collection

From December 29, 2026 at 07:30 UTC for 24 hours, compare the same
45-symbol ticker query on the paper worker and an independent collector.
Run python -m analysis.tagged_minute to inspect the local comparison.
The --watch option starts collection during the fixed window. An interrupted
collector cannot reconstruct missed receipts. Each minute allows one
attempt with up to three pages. This requires the host to be awake.

Compare the first version by vendor ID for articles created during the
study with a full 15-minute deadline. Count on-time receipts from both,
either alone or neither after the deadline. Exclude first-version conflicts
and ignore receipts after the study end. Positive median lead is the
paper worker receipt time minus the independent receipt time among articles
both collected on time. Unseen articles and outages limit inference.
The separate database cannot issue or backdate trading signals.

## December 29 paired prediction test

Hypothesis registered before the open: the one-minute collector produces
a higher average signed continuation gap than the paper worker. Use the
same five-minute signal, one-minute delay and 30-minute outcome as above.
The first eligible single-symbol vendor story per ticker must match by
article ID, version and creation time on both feeds. Each must observe
it within 15 minutes during regular trading with 37 complete minutes left
from the next minute boundary. Exclude SPY itself. Do not substitute later
matches. Keep same-minute ties. Score zero for flat initial relative moves.

Subtract the paper worker's signed gap from the independent signed gap
for each paired ticker and average equally. Missing bars prevent scoring.
Zero matches provide no estimate. Different receipt times imply different
market windows. A positive result in one session cannot establish a
repeatable advantage. These hypothetical moves exclude transaction costs.

Run python -m analysis.tagged_outcome to wait for 21:16 UTC and record
the first verified SIP result locally. The dashboard reads saved data.
No headline from this test can trigger a paper order.
During the 24-hour study the local watchdog checks for the independent
minute collector and restarts it if missing. It waits at least three
minutes between launch attempts while running. Missed observations
remain gaps because later downloads cannot establish arrival times.

The dashboard also reports a secondary timing comparison. For each
matched ticker with different receipt minutes, assign the two scores
to earlier and later regardless of collector. Average each group over
the same tickers. If all receipt minutes tie, timing is untested.
The primary collector comparison still includes ties.

## Delayed news continuation

Run python -m analysis.delayed_news. This separate December 29 check
uses the trader's first eligible NVDA receipt, matched to the same
article and version in the minute collector. Starting at 09:34 Eastern,
NVDA lagged SPY by 0.3802 percentage points over five minutes.
The saved call at 10:16:33 Eastern therefore chose SPY for 10:24–10:54.
The 50-minute wait allows delayed signal data. Quotes are scored after
11:10 Eastern. No orders are sent.

A positive initial gap selects the stock at the ask and sells at the bid,
charging 0.10% on each fill. Otherwise keep SPY for zero relative return.
SPY uses midpoints throughout. Direction is scored separately using
stock and benchmark midpoints. Missing pairs remain unscored.

The retrospective December 16–28 archive produced nine eligible
ticker-days over only three sessions. Five directions were correct.
All four stock selections lost to SPY after costs, averaging −0.243
percentage points. The five SPY selections matched the benchmark by
construction. This small clustered sample does not support trading.

## Same-time switching test on earlier NVDA sessions

Run python -m analysis.nvda_walk. This retrospective check uses August 6
through November 27, 2026, before the 20 sessions above. There is no news
filter. The first 20 sessions initialize the model. Each of 60 later days
uses the preceding 20 sessions and the sign of the current 09:34 to 09:39
Eastern price gap versus SPY. Require at least five prior matches with the
same sign and positive average net excess after removing the best match.
Otherwise stay in SPY. Outcomes cover 10:24 to 10:54 Eastern. All 60
sessions had qualifying quote pairs.

Mean contributions to the gap versus SPY in percentage points per
evaluation day, including days spent in SPY, rounded independently.

| Rule | NVDA days | Wins on NVDA days | Midpoints | Spread | Modeled charges | Net |
|---|---:|---:|---:|---:|---:|---:|
| Adaptive | 0 | 0 | 0 | 0 | 0 | 0 |
| Buy after lead | 26 | 3 | −0.06903 | −0.00470 | −0.08644 | −0.16018 |
| Buy after lag | 34 | 4 | −0.12676 | −0.00685 | −0.11285 | −0.24646 |
| Always NVDA | 60 | 7 | −0.19579 | −0.01155 | −0.19930 | −0.40663 |

The comparison assumes a standing SPY benchmark at midpoints. NVDA
purchases cross the spread and pay 0.10% per fill. SPY switching costs
are omitted. The adaptive rule matched SPY by never taking a position.
Neither directional alternative led even before costs. These are
intraday comparisons, not daily portfolio returns or evidence of a news
effect. No paper execution change follows from this test.

## Additional matched news on December 29

Run python -m analysis.news_remaining for the rest of this session.
The monitor began after the initial NVDA score and after observing
that COST and LMT had matching receipts. The rule applies to all
first matched ticker stories with trader start at or after 16:00 UTC
and an exit strictly before the close. It requires the same article
and version in both collectors. Each ticker can have one prediction.
Use the trader's next full minute as time zero. Wait until minute 22
to obtain six delayed minute opens. Positive five-minute relative
performance versus SPY selects the stock. Otherwise retain SPY.
The local and broker timestamps must precede minute 50. Never backfill
a missed decision. Score minutes 50 to 80 using the NVDA quote rules
and costs, with quotes available after minute 96. Concurrent stories
are correlated and these exploratory results exclude unpaired prices.
The monitor exits two hours after close and cannot submit orders.

## Twenty-session forward study

The broker calendar contains 20 sessions from December 30, 2026 through
January 28, 2027. The local monitor runs as python -m analysis.news_forward
--watch and stops February 1 UTC. Its calendar is stored in the local
delayed-news-v1 research archive. The local recovery launcher checks
for an existing worker before starting one.

Repeat the additional matched-news rule each session from the open.
Compare the first eligible single-ticker story in each collector and
require matching article, version and publication time. Use only
receipts within 15 minutes of publication. Each exit must be strictly
before that session's close. Keep calls in separate daily archives.
Recovery can score registered calls later but cannot create missed calls.

The primary summary is the equal-day average of measured picks minus
SPY after stock spreads and modeled charges. Within a scored day each
measured call has equal weight. The SPY choice contributes zero.
Report polls and unscored cases separately. Shared market windows,
partial coverage, and missing prices limit interpretation. This is a
research score rather than a compounded portfolio return. No paper
orders or sleep settings change.

### Separating selection from stock exposure

For each session and identical start minute, keep the number of
measured stock choices fixed. If k of n calls select stocks, the
expected gap from choosing k uniformly at random is k/n times the
average net stock gap among those n candidates. The rest stay in SPY.
Weight windows by measured calls within each session, then average
sessions equally. Subtract that baseline from the original forecast
score. Report the difference only when at least one window contains
both SPY and stock picks. Singletons and unanimous windows contribute
zero to this difference. This is a descriptive control, not a test
of statistical significance.

Run python -m analysis.news_selection on the earlier nine examples.
Across three scored days, the rule averaged −0.14984 percentage points
against SPY and the matched baseline averaged −0.17440. Only two
windows differentiated selection. The 20-session study reports its
own results separately and retains the original primary score.

## Paired holding time comparison

The December 29 COST and LMT exit comparison was registered at
16:38:46 UTC, ahead of the shared 16:54 entry. Compare 17:24 with
20:50 UTC, requiring both stocks at entry and both exits for the mean
difference. Use stock asks to bids and 10 basis points per fill versus
SPY midpoints. This does not change either original prediction.

Run python -m analysis.news_exits for the retrospective check. Use
the existing same-clock early leads and exit ten minutes before that
session's close, including the shortened December 24 session. Of seven
scored 30-minute examples, five also had eligible late quotes. These
five averaged −0.231 percentage points relative to SPY at 30 minutes
and −0.555 at the later exit. Two improved and none finished ahead.
The sample is small, reuses the earlier controls and excludes two
unpaired LMT outcomes. Run with --watch for the separate forward score.
