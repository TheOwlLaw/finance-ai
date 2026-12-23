# Research record

This is an initial publication summary of local research as of December 13, 2026. Source declarations are versioned in `config/`; generated raw data and account artifacts are not distributed. Results below are recorded observations, not a promise of reproducibility without the original vendor data, entitlements, and date coverage.

## ETF regime study

`config/strategy_experiment_v1.json` declares a SPY 200-day trend/cash rule and a 126-session cross-asset momentum rule. The latter selects from SPY, QQQ, EFA, EEM, IEF, TLT, GLD, and DBC, with a 21-session rebalance interval. Signals use prior closes and execute at a later session open. Baseline costs are 5 bps per side, with a 20 bps stress case.

Development: 2018–2020. Validation: 2021–2023. Later historical evaluation: 2024–December 11, 2026. The original IEX attempt failed coverage checks; the recorded comparison below uses SIP data.

| Rule | Validation return | SPY | Later historical return | SPY | Original gate |
| --- | ---: | ---: | ---: | ---: | --- |
| SPY trend / cash | 24.76% | 32.33% | 40.66% | 54.19% | Rejected |
| Cross-asset momentum | 48.89% | 32.33% | 78.33% | 54.19% | Rejected |

Momentum had positive annual validation excess in only one year and a worse later drawdown (−20.75% versus SPY's −18.75%). Its larger aggregate return did not pass the declared consistency and drawdown requirements. Those criteria were not relaxed after inspecting the results.

## SEC insider purchase study

`config/insider_experiment_v1.json` declares original Form 4 direct common/ordinary-share purchase disclosures, one officer/director owner, qualifying disclosed notional of at least $500,000, price of at least $5, limited filing delay, and conservative plan/footnote filters. A fixed accession hash selects one eighth of eligible filings independently of returns.

Entry is the first SPY trading-session open strictly after filing day; exit is the twentieth session close. Exact acceptance times are unavailable in the bulk tables, so same-day entry is forbidden. Validation uses 2023 filings; later historical evaluation uses 2024 through September 2026.

| Period | Priced events / signals | Mean excess at 10 bps per side | At 30 bps per side |
| --- | ---: | ---: | ---: |
| Validation | 40 / 42 | +0.22 percentage points | −0.19 percentage points |
| Later historical evaluation | 118 / 126 | −1.23 percentage points | −1.63 percentage points |

**Rejected.** The original gate also penalizes missing-price events as full losses. Events overlap; these means are neither portfolio returns nor independent significance tests. Purchase code P is not independent verification of an exchange purchase. Delayed disclosures do not reveal contemporaneous private trading intent.

### Multiple buyers at the same issuer

Run `python -m finance_ai.insider_clusters` from the project root with the 15 local Form 345 archives under `data/sec_insider` and Alpaca data access. The read-only study writes to `research_runs/cluster-v1`. It reuses the original disclosure filters with sampling disabled and a $100,000 minimum per filing. Two different owner CIKs must disclose qualifying purchases for the same issuer CIK and ticker within seven calendar days. The second filing starts a 30-calendar-day issuer cooldown. Placeholder symbols are excluded.

The 2023 Q1 through 2026 Q3 archives yielded 4,748 candidate filings and 588 clusters across 467 symbols after placeholder exclusions. The first qualifying filing was March 20, 2023. Measure from the next SPY session open through the twentieth session close. Returns below are event averages relative to gross SPY. Windows overlap and issuer identifiers are not verified against historical listings. The single-issuer sensitivity check uses the full archive to flag ticker ambiguity only after scoring. This is exploratory research on previously studied dates.

| Filing period | Priced / signals | Mean excess at 10 bps per side | Median excess | Mean excess at 30 bps per side |
| --- | ---: | ---: | ---: | ---: |
| 2023 | 108 / 110 | +2.58 pp | +2.38 pp | +2.16 pp |
| 2024 through September 2026 | 469 / 478 | -0.37 pp | -1.01 pp | -0.77 pp |

**Rejected for paper trading.** Only 218 of 469 later observations beat SPY at 10 bps per side. Mean excess fell to -0.74 percentage points without the best five events, -0.42 with equal issuer weights and -0.41 excluding ambiguous symbols. Treating missing prices as total losses gave -2.25 points. The 166 priced 2026 events averaged +0.12 points at 10 bps per side, too small to survive the higher cost assumption.


## Prospective paper experiment

`config/paper_trial_v1.json` preserves the rejected historical result and explicitly starts a new exploratory observation period. It uses the unchanged 126-session rule against real SPY paper fills, with two $100 virtual allocations, 10 bps additional modeled costs per fill, a $25 strategy loss stop, and a 63-session evaluation horizon. Broker executions and quote gates can differ from the historical simulation.

At initial publication the maintainer's trial was armed but had no fills. A fresh clone has no trial state. This experiment can gather later evidence and exercise execution; it cannot undo historical rejection or establish persistent outperformance from a short sample. Paper dividend handling remains incomplete, so trial outputs are price-based returns rather than verified economic total returns.

Run `finance-events trial-preflight` after the previous regular-session close has settled to check readiness for the first paper entry. The command uses the next session from the broker calendar to preview the signal, checks account identity, capacity, and candidate assets, and leaves trial signals and orders untouched. The first live cycle performs the quote and spread checks during the frozen entry window.

The preflight also checks USD denomination, finite buying power and the
account's current daily loss against the configured limit. The execution
section distinguishes the local arming flag, kill switch, provider-health
freeze and other execution holds. A provider freeze can persist until the
worker completes its next healthy cycle. The preflight never clears holds.
Its after-hours result is a snapshot and cannot guarantee an opening fill.

## New hypotheses

### Earnings reaction continuation

`config/earnings_reaction_v1.json` tests whether at least two percentage points of SPY-relative appreciation around an original Item 2.02 filing persist over the next five trading sessions. It measures the reaction from the close before filing day through the close of the first session after filing day. Entry is the following open. This measures a price response, which can include news other than earnings. See the [research review on post-earnings-announcement drift](https://static.uni-graz.at/fileadmin/sowi/Working_Paper/2020-04_Fink.pdf).

The historical screen used the seven issuers and archived prices from the guidance study. It selected and priced 22 of 77 issuer filing days. The following values are mean five-session excess returns against SPY in percentage points, after charging the stated cost on each stock trade.

| Filing year | Events | 10 bps per side | 30 bps per side |
| --- | ---: | ---: | ---: |
| 2024 | 11 | +1.15 | +0.75 |
| 2025 | 4 | +0.11 | -0.29 |
| 2026 through September | 7 | +2.24 | +1.83 |

The screen failed its original criteria in 2025. The sample contained four qualifying events, below the five-event minimum, and mean excess was negative at the higher cost. These results describe individual events that can overlap. They cannot be interpreted as portfolio returns. The issuer universe uses currently known companies and the price archive was previously used for research. This strategy remains a research hypothesis.

To reproduce with the original local archive, run `python -m finance_ai.earnings_reaction --output research_runs/earnings-reaction-replay.json`. Use a new output path on each run. Stored inputs include corporate filing hashes, the calendar hash and adjusted bar hashes.

After the event screen, a separate portfolio diagnostic reused the guidance study allocation. Each signal converted 20% of prior-close portfolio equity from SPY into the stock, with at most three positions. All 22 entries fit. Both funding trades and both stock trades paid costs. The simulation ran from January 2, 2024 through October 30, 2026. The comparator was gross buy-and-hold SPY.

| Cost per side | Portfolio | Gross SPY | Excess |
| --- | ---: | ---: | ---: |
| 10 bps | 72.80% | 65.30% | +7.50 pp |
| 30 bps | 66.14% | 65.30% | +0.83 pp |

All three series had an 18.75% maximum drawdown. At 30 bps the portfolio lagged SPY in 2024 and 2025. Dropping Walmart's five events changed full-period excess at 30 bps from +0.83 to -1.41 percentage points. This sensitivity check was exploratory and does not revise the event screen's rejection.

To reproduce the main portfolio diagnostic, add `--portfolio-plan config/earnings_reaction_portfolio_v1.json` to the command above and choose a new output path.

The separate [issuer expansion](../config/earnings_reaction_expansion_v1.json) applied the same event rule to 14 additional large US companies. It used SEC submissions metadata for filing dates and required Item 2.02, with original response hashes retained. All 14 issuer lookups passed, and every selected event had matched adjusted prices. Of 168 issuer filing days, 52 met the signal rule.

| Filing year | Events | 10 bps per side | 30 bps per side |
| --- | ---: | ---: | ---: |
| 2024 | 19 | -0.84 pp | -1.24 pp |
| 2025 | 16 | -1.24 pp | -1.64 pp |
| 2026 through September | 17 | -1.29 pp | -1.69 pp |

The additional cohort failed in every year at both cost assumptions. This is an event study over a separate current-issuer sample, with possible overlap and the same retrospective data limitations. Reproduce using `python -m finance_ai.earnings_expansion --output-dir research_runs/earnings-reaction-issuer-expansion-v1`.

### Volatility curve and SPY timing

The rule holds cash when the 30-day VIX close exceeds the three-month volatility index close from two SPY sessions earlier. Otherwise it holds SPY. Positions change at the open. The lag gives the published observations time to arrive and is an assumption about availability. Prices are adjusted, the SPY comparator is gross, and modeled cash earns zero. Sources: [30-day VIX via FRED](https://fred.stlouisfed.org/series/VIXCLS) and [three-month VIX via FRED](https://fred.stlouisfed.org/series/VXVCLS).

The original range failed coverage checks because available SPY data began on January 4, 2016. A separate coverage declaration moved the first eligible trade to January 6 after two warmup sessions. The signal, costs and acceptance criteria were kept fixed before any returns were evaluated.

| Period | Overlay at 10 bps per side | Overlay at 30 bps per side | Gross SPY |
| --- | ---: | ---: | ---: |
| Jan 2016 to Dec 2019 | +32.17% | +16.75% | +73.78% |
| 2020 to 2022 | +1.29% | -5.37% | +23.99% |
| Jan 2023 to Oct 2026 | +92.23% | +78.87% | +106.14% |

The overlay failed in every period. At the lower cost, the most recent maximum drawdown fell from 18.75% to 11.86%, while the two earlier drawdowns were slightly worse than SPY. Current historical releases cannot certify what was available on every past date. The results support rejecting this particular rule and do not evaluate other possible uses of volatility data.

Reproduce with `python -m finance_ai.volatility_curve --coverage-plan config/volatility_curve_coverage_v1.json --output-dir research_runs/vix-term-structure-spy-cash-available-history-v1`.

### Sector breadth versus SPY trend

The weekly rule holds SPY when at least five of nine established sector ETFs are above their 200-session average. It uses the prior close, trades at the first session open of the week and holds zero-yield cash when breadth is weaker. The nine-fund panel is a limited market breadth proxy. The comparison includes gross SPY and a weekly SPY-only trend rule with matching costs. [Sector ETF reference](https://www.ssga.com/us/en/institutional/capabilities/equities/sector-investing/sector-and-industry-etfs)

| Evaluation period | Sector breadth at 10 bps per side | SPY trend at 10 bps per side | Gross SPY |
| --- | ---: | ---: | ---: |
| 2017–2019 | +37.23% | +27.01% | +50.71% |
| 2020–2022 | -0.85% | +27.42% | +23.99% |
| Jan 2023 to Oct 2026 | +66.98% | +68.65% | +106.14% |

The rule reduced drawdown versus gross SPY in every period but lagged on total return at both 10 and 30 bps per side. Sector breadth beat the SPY-only trend rule only in the earliest period. The declared joint return and drawdown test rejected the strategy.

Reproduce with `python -m finance_ai.sector_breadth --output-dir research_runs/sector-breadth-spy-cash-v1`. The study retains source digests, the complete calendar and every simulated fill.

Run `python -m finance_ai.source_quality` to audit first captures from the last 48 hours using a read-only ledger connection. The report separates missing/future source times, late arrivals and captures inside the 900-second decision window. It includes late and unknown-time events in the denominator rather than silently excluding them. Initial backfill, feed polling cadence and machine downtime affect these measurements; they do not independently measure vendor speed or forecasting accuracy. Providers without new captured events are absent, not certified healthy by this report.

Whole-account benchmark reports include idle cash and any account activity. A flat cash account can show positive excess when SPY falls. That comparison does not attribute returns to this predictor; assess the separately recorded prospective trial and its actual fills before making strategy claims.

Before testing another signal family, declare availability times, the universe, costs, execution timing, evaluation periods, coverage rules, and decision criteria. Preserve failures. Once historical results have informed selection, describe subsequent observations as prospective exploratory evidence rather than an untouched historical holdout.

## Monthly sector rotation

Rejected. The [rule](../config/sector_rotation_v1.json) was recorded before scoring rotation on the previously studied breadth panel. Only 2020 through 2022 beat both controls at both costs. The latest period trailed even the equal allocation by over 41 percentage points at 10 bp per side.

| Period | Cost per side | Rotation | Equal sectors | Gross SPY | Rotation drawdown | SPY drawdown |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2017-19 | 10 bp | 31.06% | 41.63% | 50.71% | 15.33% | 19.33% |
| 2017-19 | 30 bp | 25.84% | 40.85% | 50.71% | 15.58% | 19.33% |
| 2020-22 | 10 bp | 48.40% | 34.33% | 23.99% | 33.22% | 33.79% |
| 2020-22 | 30 bp | 41.32% | 33.50% | 23.99% | 33.31% | 33.79% |
| 2023-Oct 2026 | 10 bp | 33.28% | 74.80% | 106.14% | 18.35% | 18.75% |
| 2023-Oct 2026 | 30 bp | 26.37% | 73.66% | 106.14% | 18.93% | 18.75% |

Returns are cumulative with fresh capital in each period. At each monthly open the strategy buys the three strongest sectors over 126 sessions through the previous close. The equal allocation resets all nine monthly. Both pay for actual changes in holdings and entry and exit. Drawdowns use daily closing equity. Adjusted historical bars approximate distributions. This is exploratory and reuses the same fixed sector universe.

Run `python -m finance_ai.sector_rotation` from the project root with the original private breadth archive. The runner checks the calendar, prices and declaration against the pinned result before scoring. The local report `rotation-ae8cb25d68605df3.json` includes every monthly selection.

## Quarterly revenue outlook growth

Rejected. A review of 103 archived exhibits found zero matches for the standalone annual range grammar. AMD and NVIDIA used recurring quarterly outlook wording, so the [quarterly rule](../config/quarterly_outlook_v1.json) was recorded before scoring on this reused sample. It compares two successive projections for different fiscal quarters. Seasonality can drive the change. This measure does not capture revisions for the same quarter or surprises versus analyst estimates.

Of 22 original Item 2.02 filings, 20 had a prior consecutive quarter and 15 projected growth of at least 10%. Identical estimates across exhibits counted once. The model entered at the second session open after filing and exited at the fifth holding-session close. The figures are mean stock returns after modeled costs minus gross SPY returns over matching windows, in percentage points. They are event averages, not annual portfolio returns.

| Filing period or issuer | Events | 10 bp per side | 30 bp per side |
| --- | ---: | ---: | ---: |
| 2024 | 5 | -4.53 | -4.90 |
| 2025 | 5 | -1.53 | -1.93 |
| 2026 through September | 5 | +0.56 | +0.16 |
| AMD | 6 | +1.22 | +0.82 |
| NVIDIA | 9 | -3.87 | -4.25 |

Run `python -m finance_ai.quarterly_outlook` with the private guidance archive. The local output `quarterly-outlook-b9f7961e2cb66f53.json` retains the filing pairs, selection decisions and matched outcomes. The small sample and issuer selection by available wording limit generalization.

## Reported revenue above the company forecast

Rejected. This [same-quarter test](../config/revenue_surprise_v1.json) matched 20 consecutive filing pairs in the previously studied AMD and NVIDIA archive. The parser checks the release title for the fiscal period, reconciles quarterly table revenue in millions with the rounded headline, and compares it to the earlier outlook for that quarter. It uses the upper end of the stated range, including either an absolute or percentage allowance. An exact tie does not qualify. Intervening guidance updates and analyst expectations are outside this measure.

Fifteen observations qualified. The average five-session excess return was **-0.74 percentage points** at 10 basis points per side and **-1.14 points** at 30. Entry was the second open strictly after filing, with exit at the fifth holding close. Each comparison uses gross SPY over the same window.

| Group | Events | Excess at 10 bp | Excess at 30 bp |
| --- | ---: | ---: | ---: |
| 2024 | 3 | -4.20 pp | -4.58 pp |
| 2025 | 6 | -0.88 pp | -1.28 pp |
| 2026 through September | 6 | +1.13 pp | +0.72 pp |
| AMD | 5 | +4.74 pp | +4.31 pp |
| NVIDIA | 10 | -3.48 pp | -3.87 pp |

All ten NVIDIA pairs qualified, leaving no within-company comparison against quarters below the cutoff. All five selected AMD events beat SPY at both costs. Excluding the largest AMD win left +2.68 points on average at 30 bp. That last check was added after seeing the results. Selecting AMD alone now would require new observations for validation. These small, reused samples do not support changing the paper strategy.

Run `python -m finance_ai.revenue_surprise` with the private guidance archive. The local audit is `revenue-surprise-40dcac1b1421655c.json`.

## AMD replication on earlier filings

Rejected. The [2019 through 2023 study](../config/amd_revenue_earlier_v1.json) followed the five AMD wins in the later sample. It used the same threshold, second-open entry and five-session window. Of 22 original Item 2.02 filings, one seeded the forecast and one preliminary release on October 6, 2022 interrupted the sequence. The November 1 final release could therefore supply a new forecast but could not be scored against the earlier one. This left 19 of 20 required pairs. Older releases needed wording normalization to separate quarterly revenue from full-year totals. The pair list was saved before fetching prices.

| Average excess over matched SPY | 10 bp per side | 30 bp per side |
| --- | ---: | ---: |
| Above forecast ceiling, 7 events | +3.23 pp | +2.82 pp |
| Above ceiling excluding largest win, 6 events | -0.05 pp | -0.45 pp |
| At or below ceiling, 12 events | +3.66 pp | +3.25 pp |

Only four of seven signals beat SPY. The seven occurred consecutively from October 2020 through May 2022, so calendar effects could explain the difference between groups. The rule failed the coverage, control comparison and largest-win checks. AMD was selected after seeing later returns, making this an exploratory replication.

Run `python -m finance_ai.amd_earlier` with SEC contact settings and Alpaca paper data credentials. The private archive under `research_runs/amd-revenue-earlier-v1` contains the frozen pairs and `result-6bced08de155b4d2.json`. Two local runs produced the same result identifier.

## How much does the rotation date matter?

The [schedule audit](../config/momentum_schedule_v1.json) evaluated all 21 offsets of the frozen 126-session momentum rule on the original adjusted SIP panel. Every run buys at the same first open using earlier closes. Offset zero keeps the original cadence. Other offsets shorten the first holding interval to 1 through 20 sessions, then revisit the decision every 21 sessions. The benchmark pays the same entry cost and both books end at closing marks. This isolates scheduling sensitivity in the historical simulator. It does not reproduce intraday paper fills or the paper stop.

Cumulative excess over SPY in percentage points at the trial's 10 bp per fill follows. The 21 paths share prices and are highly correlated. Their counts cannot be interpreted as independent trials or win probabilities.

| Period | Ahead of SPY | Minimum | Median | Maximum | Original schedule |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2018-2020 | 0/21 | -81.13 | -63.21 | -33.30 | -52.75 |
| 2021-2023 | 17/21 | -13.40 | +13.98 | +35.79 | +15.36 |
| 2024-Dec 11 2026 | 12/21 | -30.99 | +8.73 | +63.97 | +22.00 |

At 5 bp the corresponding counts were 0, 19 and 12. At 20 bp they were 0, 16 and 11. No schedule was selected. The results reinforce the original rejection.

Run `python -m finance_ai.momentum_schedule` with the archived SIP panel to reproduce `momentum-schedule-ec90fad0df32832a.json`. Add `--recent` for a read-only check of the latest five settled closes using the broker calendar. DBC led on December 9, 10, 11, 14 and 15, 2026. Its 126-session return exceeded the next option by 0.11, 1.59, 0.63, 0.99 and 1.79 percentage points respectively. The runner-up was EFA on the first date and cash thereafter. These are trailing return gaps, not forecasts.

## Staggering the momentum allocation

Rejected. The [declared allocation](../config/staggered_momentum_v1.json) splits capital 21 ways. Each part starts at the same opening auction using a different one of the last 21 completed signals. Each subsequent open updates the oldest part. Holdings drift independently. The study assumes fractional units, no minimum order size and closing marks with no terminal sale. The original strategy was independently checked against the original simulator in all six scenarios.

| Period | Cost per fill | Staggered return | Original return | Gross SPY | Staggered drawdown | Original drawdown |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2018-20 | 10 bp | -13.75% | -5.77% | 47.13% | 33.29% | 28.75% |
| 2021-23 | 10 bp | 46.51% | 47.63% | 32.40% | 20.70% | 19.42% |
| 2024-Dec 11 2026 | 10 bp | 61.01% | 76.11% | 54.27% | 25.81% | 20.91% |
| 2018-20 | 20 bp | -16.82% | -9.19% | 47.13% | 34.56% | 29.88% |
| 2021-23 | 20 bp | 43.64% | 45.14% | 32.40% | 20.90% | 19.42% |
| 2024-Dec 11 2026 | 20 bp | 56.70% | 71.76% | 54.27% | 26.47% | 21.23% |

The staggered portfolio had lower returns and deeper closing drawdowns than the original in every comparison. At 10 bp the standard deviation of 63-session excess returns fell from 11.64 to 10.81 percentage points in the latest period, but the number of starts beating gross SPY fell from 336 to 314 of 678. Median excess fell from -0.08 to -0.74 points. These overlapping windows share most observations. Their counts are descriptive and do not estimate independent win probabilities. This retrospective check uses opening prices and omits the paper stop and intraday execution conditions.

Run `python -m finance_ai.staggered_momentum` against the original SIP archive. Two runs produced `staggered-dceace8b87a0172c.json` locally.

## Entry timing inside the paper window

The [entry timing replay](../config/momentum_entry_delay_v1.json) used the existing January 2024 through December 11, 2026 SIP period and 10 bp per fill on both books. All 26 required symbol-days had the opening minute and each delayed minute. Every rotation kept the same signal. Purchases, sales and the initial benchmark purchase all used the specified delay.

| Time in New York | Momentum | SPY | Excess | Momentum drawdown |
| --- | ---: | ---: | ---: | ---: |
| Daily open | 76.11% | 54.12% | +22.00 pp | 20.91% |
| 09:35 | 71.76% | 53.95% | +17.81 pp | 21.45% |
| 09:40 | 72.94% | 54.19% | +18.75 pp | 21.55% |
| 09:44 | 74.50% | 54.24% | +20.26 pp | 21.52% |

At five minutes the cumulative excess fell by 4.18 percentage points using unrounded returns. All three delays reduced excess and deepened drawdown. This reuses a favorable historical period. It cannot establish that a specific minute is preferable or that the strategy works across periods.

Run `python -m finance_ai.entry_delay` with the original SIP archive and market-data credentials. The historical fill proxy multiplies the adjusted daily open by the ratio of the delayed raw minute open to the raw 09:30 minute open. The replay withholds a delayed scenario if either minute is missing. It preserves closing marks and omits intraday spread checks, order latency, share rounding and the trial stop. Actual broker fills remain the forward measurement. Fresh retrieval and cached replay both produced `result-b875907a3669c768.json`.

## Cross-market forward comparison

The [challenger](../config/cross_market_shadow_v1.json) ranks eight ETFs by returns over 21, 63 and 126 sessions scaled by recent volatility and horizon. It requires positive 21- and 63-session returns, a positive combined score and a close above the 50-session average. It can hold cash. The other 15 funds provide context only. They do not add votes or independent confirmations to the ranking.

The first saved observation at 2026-12-16 01:29:29 UTC used the December 15 close. The challenger selected IEF and the original rule selected DBC. All nine tracked sectors were below their 50-session means. DBC returned +1.79% over 126 sessions but -7.76% over 21 and -14.35% over 63. IEF returned +2.71% and +2.63% over the shorter windows. A separate IEX check agreed with the 21-session return signs for IEF, TLT, SPY and DBC. Historical adjusted data can change. No outcome is implied.

The first payload SHA-256 is `4345940a19c6b877263d9a6f4e36bf87244e14da9c12993dbb73b5410126155d`. The first forecast for a close is retained locally. Run these commands from the project root with paper data access.

```sh
python -m finance_ai.cross_market
python -m finance_ai.cross_market_score research_runs/cross-market-shadow-v1/2026-12-15.json
```

The second command checks the saved inputs and recomputes the selection. It waits for 21 completed sessions before scoring next-open to final-close performance at 10 bp per fill against both comparators. This is a separate simulated comparison without orders. The existing 63-session paper trial retains its own execution policy. The research commands also run on demand.

The local serve worker checks the challenger after the armed trial reports that the market is closed. It waits for the latest close to settle, skips new checks within 45 minutes of the next open and normally rechecks hourly. It preserves the first observation for each date and evaluates the oldest outstanding forecast. A measured result is stored beside its input as a .score.json file. Additional mature records drain one per check with a ten-minute cooldown. The dashboard reads the latest recorded summary from worker output. The date matters if data access fails or the PC sleeps. Missed forecasts are never backdated. The automated comparison depends on an active paper trial, an awake computer and write access to research_runs. It does not place challenger orders.

## Extended entry-delay check

Run `python -m finance_ai.entry_delay --full` to include both earlier periods and a continuous 2018 through December 11, 2026 replay. With no resets, the original daily open model returned +116.37% versus +199.06% for SPY. At 09:44 ET it returned +109.56% versus +199.07%. The 09:35 replay lacked a DBC minute on September 2, 2021 and 09:40 lacked an IEF minute on November 30, 2018. Both continuous results were withheld. The favorable latest period did not extend to the full history.

## Does weak breadth support the Treasury forecast?

The December 15 signal had zero of nine sector ETFs above their 50-session means and a falling 21-session HYG/LQD price ratio. This ratio also reflects differing interest-rate exposures. The [diagnostic](../config/breadth_credit_v1.json) replayed the saved model rules on a 23-fund adjusted SIP panel from January 2016 through October 2026, allowing 126 sessions of history and 21 sessions for outcomes. Each group takes its first matching close and skips overlapping holding windows. Groups can overlap one another. Both sides pay 10 bp on next-open entry and on sale at the 21st close.

| Zero-breadth condition | Matching closes | Windows | IEF wins vs SPY | Median IEF minus SPY | Median IEF minus DBC |
| --- | ---: | ---: | ---: | ---: | ---: |
| All | 97 | 18 | 3 | -3.56 pp | +0.26 pp |
| Falling ratio | 68 | 14 | 2 | -5.02 pp | -0.41 pp |
| Flat or rising ratio | 29 | 10 | 2 | -4.34 pp | +0.26 pp |

The current condition failed the 20-window minimum and both median comparisons. The challenger itself beat SPY in 3 of 14 windows with median excess of -4.49 points. Against momentum it won twice, tied seven times and lost five times. It selected IEF in just four of the 14 windows, with one win over SPY. None of those four paired IEF with a DBC momentum selection. The broader sample therefore gives limited evidence about the exact disagreement today. No selection rule was changed.

Run `python -m finance_ai.breadth_credit` with Alpaca paper data credentials. The local audit is `research_runs/breadth-credit-analogues-v1/result-e31a03c13a78d942.json`.

## Prospective headline comparison

The [fixed study](../config/issuer_headline_v1.json) tests whether explicit guidance increases and contract wins predict positive one-session excess returns. It uses the first fresh, single-symbol observation per issuer and eligible entry session across 22 companies. The original vendor tag list must contain exactly one ticker. The local archive retains the first classification even if wording later changes. The study starts with new observations only.

The first regular open at least 15 minutes after classification sets the entry. A story arriving during regular hours therefore waits until a later session. Both the stock and SPY use adjusted SIP open and close prices for the same day. Stock returns include 10 bp per side. SPY is gross. Measurement waits at least 16 minutes after the scheduled close and retries missing prices. Each cycle handles at most one mature observation.

The dashboard shows the number recorded, number scored and mean excess among priced events for each group. The comparison group includes all other qualifying headlines, including uncertain language. A keyword match can misidentify the subject or miss context. Same-day events can share market exposures. The predeclared minimum is 30 positive issuer sessions across 10 companies and 20 dates, full pricing coverage and positive average excess above the comparison group. Even meeting those criteria cannot activate orders. No performance has been established.

### Headline attribution audit

The [second version](../config/issuer_headline_v2.json) replaces the original keyword-only test for new observations. No V1 predictions had been recorded at the ledger check before the change. The new plan has its own hash. It requires the company name to lead the headline and immediately precede the action. Ambiguous award wording stays in the comparison group. This conservative grammar can miss valid announcements, subsidiaries and headlines with prefixes.

Run `python -m finance_ai.headline_audit` for a read-only check of the 45-symbol feed from November 15 through December 15, 2026 UTC. The paginated retrieval yielded 1,011 unique articles with 1,002 single-issuer tags on the study list. Peak creation volume was 15 articles per 15 minutes. That count does not measure delivery delays or guarantee live coverage. All three V1 matches named a different recipient from the tagged issuer. V2 accepted none. The same articles informed the correction, so this is a regression check only. No historical stories were entered as prospective observations. The sample provides no evidence of positive predictive value or sufficient signal frequency.

## Options context for forward forecasts

After the equity forecast is saved, the local worker requests [Alpaca indicative option chains](https://docs.alpaca.markets/us/reference/optionchain) for SPY and the two model selections, excluding cash. Alpaca modifies indicative quotes and delays trades. These readings describe the vendor snapshot. They do not establish an executable price or a direction for future stock returns.

The worker checks the third Friday nearest 30 days out and takes one page of up to 1,000 contracts per symbol. It withholds incomplete chains. Eligible contracts have positive two-sided quotes, a spread no wider than 15% of midpoint and absolute delta from 0.20 to 0.30. Quote times must fall from five minutes before the regular close to 16 minutes after it. Pairs must be within 60 seconds and 0.03 absolute delta of each other. Of those, the closest pair to 0.25 absolute delta supplies put implied volatility minus call implied volatility. The method can miss holiday-adjusted expiries. The API does not provide a separate freshness timestamp for the model Greeks in these snapshots.

The first December 15 observation for January 15 expiry produced +7.24 volatility points for SPY and +0.69 for IEF. DBC lacked a comparable pair. The local archive under `research_runs/indicative-skew-v1` links each snapshot to the original forecast hash and contains raw vendor responses. The two model selections stay frozen. Future research can compare this context with realized outcomes once enough separate sessions have matured.

### Can options flag future SPY losses?

Run `python -m finance_ai.skew_evaluation` from the project root or select **Check SPY loss prediction history** in the paper dashboard. The [study plan](../config/spy_skew_risk_v1.json) compares the put minus call implied volatility gap with trailing realized volatility. Each observation must link to a saved forecast before the next open. Missing quotes stay unclassified. A mismatched archive triggers review.

The outcome is SPY's return from the next open through the 21st close after 10 basis points per fill. AUC estimates how often a loss received a higher risk score than a nonloss, with half credit for ties. The primary sample skips overlapping sessions. The CLI also reports all completed observations for comparison. A descriptive pass requires 20 nonoverlapping windows, at least five of each outcome and an AUC above both 0.5 and the baseline. This study cannot change orders or establish profitability.

### Analyst rating changes

The forward news collector tracks explicit upgrades and downgrades separately from issuer announcements. It requires a single issuer tag and matches the company immediately after the action verb. This avoids treating a bank rating another company as a rating of the bank. The analyst identity is not independently verified. The strict wording filter misses some legitimate reports.

The hypothesis is that upgraded stocks outperform downgraded stocks over the next eligible regular session. Each group reports the return from buying the stock at the open and selling at the close after 10 bp per fill, less gross SPY. A negative downgrade return does not represent a short trade. The first qualifying rating per issuer and entry session counts. The issuer study can include the same article, so never sum both studies. Only first observations within 15 minutes qualify and entry requires another 15 minutes of lead time. No orders are generated.

Running `python -m finance_ai.headline_audit` on the November 15 to December 16 UTC sample in 2026 found one upgrade and five downgrades in 1,011 articles. This checks coverage only. The historical articles are excluded from forward scoring. The observed peak of 15 creations in 15 minutes does not rule out missing stories during bursts of updates because Alpaca [orders news by update time](https://docs.alpaca.markets/us/reference/news-3).

### Does the challenger improve portfolio returns?

The fixed risk-adjusted rule beat SPY in one of 21 full-period replays and the original momentum rule in seven. Keep it in observation. The [individual runs](rotation-replay.csv) report returns and drawdowns as fractions. The table gives median cumulative returns across starts.

| Period | Challenger | Momentum | SPY | Challenger wins vs SPY |
| --- | ---: | ---: | ---: | ---: |
| 2017 through Oct 2026 | 161.18% | 178.73% | 285.86% | 1/21 |
| 2017 through 2023 | 61.59% | 61.67% | 134.99% | 0/21 |
| 2024 through Oct 2026 | 61.29% | 75.50% | 63.09% | 10/21 |

Median full-period maximum drawdown measured at daily closes was 29.77% for the challenger, 36.92% for momentum and 33.79% for SPY. Each start shifts the first entry and the SPY purchase together by zero to twenty sessions. These paths overlap heavily. The subperiods restart in cash. The models use prior closes, trade at the next open every 21 sessions when holdings change, and liquidate at the final close. The simulation charges 10 basis points per fill, allows fractional shares and earns zero on idle cash. Actual paper entries use intraday quotes. Historical adjusted prices and today's fixed universe limit interpretation. No start was selected for trading.

Run `python -m finance_ai.breadth_credit` to populate the local SIP cache, then `python -m finance_ai.rotation_replay`. The latter verifies input hashes and session coverage and writes a local report with decision hashes. The original report identifier was `rotation-be388f3633ac5eeb`. Data revisions can change results.

### Where the rotation models lost ground

Run `python -m finance_ai.rotation_attribution` after the rotation replay. This decomposes the log ratio of terminal wealth to SPY wealth. Multiply natural log ratios by 100 to get the additive units below. Figures are means across 21 overlapping starts from 2017 through October 2026. They are distinct from percentage-point differences in cumulative returns.

| Model | Rising SPY | Flat or falling SPY | Extra costs | Total |
| --- | ---: | ---: | ---: | ---: |
| Momentum | -91.65 | +67.43 | -8.47 | -32.69 |
| Challenger | -116.75 | +93.82 | -14.30 | -37.23 |
| SPY preference | -98.92 | +73.89 | -10.06 | -35.09 |

Each interval starts at the rebalance open and ends at the following rebalance open or the final close. Realized SPY direction is known only afterward. The analysis assigns overnight gaps to the outgoing holding and subtracts costs relative to buying and selling SPY once. All 126 original model and period combinations reconcile to the prior replay. Components are rounded separately.

**Rejected experiment.** After seeing the first two rows, we [specified one change](../config/spy_priority_v1.json) and ran `python -m finance_ai.spy_priority`. Prefer SPY whenever it passes the existing eligibility test. Otherwise keep the challenger selection. The rule recovered some upside but gave up more defensive gains. It beat SPY on 6 of 21 full-period starts and 5 of 21 in each subperiod. The median paired cumulative gap to SPY was -147.00 percentage points overall, -67.90 through 2023 and -15.37 from 2024 onward. Median maximum drawdown improved to 28.92% versus 33.79% for SPY overall. The rule failed the return screen in every period. These were reused historical samples. No change to paper orders.

### Does switching between QQQ and SPY add value?

**Rejected.** The [fixed rule](../config/relative_leadership_v1.json) bought the stronger fund over the preceding 63 sessions, resolving ties in favor of SPY. It traded at the next open every 21 sessions when the leader changed. All accounts paid 10 basis points per fill including the final sale. The table shows median paired differences in cumulative net return, in percentage points, across 21 overlapping starts per period.

| Period | vs SPY | vs QQQ | vs initial 50/50 mix | vs exposure comparison |
| --- | ---: | ---: | ---: | ---: |
| 2017 through Oct 2026 | +97.13 | −117.88 | −10.38 | −36.70 |
| 2017 through 2023 | +88.83 | −25.73 | +31.20 | +11.73 |
| 2024 through Oct 2026 | −17.53 | −21.58 | −19.49 | −19.70 |

The strategy beat SPY on 20 full-period starts but beat the 50/50 mix on only eight. Both passive mixes buy once and drift. The exposure comparison sets QQQ's initial weight to the fraction of sessions the strategy ultimately held QQQ. That requires hindsight and serves only to diagnose exposure. It cannot be traded prospectively.

In the recent period the rule lost to SPY on every start even before costs, with a median gross gap of −14.69 points. Median maximum drawdown was 21.81% versus 18.75% for SPY. These exploratory windows reuse market history. The rule stays outside paper execution.

Run `python -m finance_ai.relative_leadership` with the breadth-credit cache. The [63 runs](relative-leadership.csv) use fractions for weights, returns and drawdowns. The local report identifier is `leadership-9cb2cab35e51857f`.

### Why a falling fund can still lead

Open **What drives the 126-session choice?** in the cross-market panel. The dashboard checks the archived forecast against the worker hash, reconstructs the momentum choice and splits each return into consecutive 63-session periods. The latest 21 sessions overlap the second period. USO, DBA and DBB are context funds and cannot win the ranking.

At the December 15, 2026 close, DBC gained 18.85% in the earlier half and lost 14.35% in the later half. Compounding left it up 1.79%, the only positive return among eight candidates. Over the latest 21 sessions DBC fell 7.76%, USO fell 12.49%, DBA fell 2.22% and DBB fell 10.43%.

The dashboard also appends 21 unchanged closes to each price history and recomputes the leader one session at a time. In that snapshot the first change was to IEF on session 17. That illustrates sensitivity to the starting price alone. It neither predicts the next winner nor changes the actual 21-session rebalance schedule.
### NASA procurement observations

The [NASA press release endpoint](https://www.nasa.gov/wp-json/wp/v2/press-release?search=contract&per_page=10) supplies the ten latest releases matching "contract". Every five minutes the observer checks for NASA award and selection headlines on official news-release URLs. It preserves the original publication time separately from the modification time, local observation time and source response hash. The initial retrieval found six matches. These include multi-vendor selections and may include non-contract awards. Narrow wording and the ten-item limit may miss other awards.

The classifier rejects directional theses for this source. An issuer mention alone cannot establish the recipient, obligated dollars, incremental revenue or when markets first learned about the event. An older notice remains historical even when first retrieved today. No lead over issuer news has been established.

### Did NASA provide an earlier entry?

The [timing audit](../src/finance_ai/nasa_timing.py) reviewed three hand-picked cases from the first six archived notices. NASA's updated releases preceded both matched headlines, but the same regular-session entry was available from either source. There is no evidence here for an earlier opening trade.

| Reviewed notice | Minutes before matched update | Eligible open | Stock excess vs SPY |
| --- | ---: | --- | ---: |
| [Viasat](https://www.nasa.gov/news-release/nasa-announces-ka-band-satellite-relay-awards-for-space-communications/) | Unknown | Nov 5, 2026 | −4.60 pp |
| [Northrop Grumman](https://www.nasa.gov/news-release/nasa-awards-contract-for-noaas-near-earth-orbit-network-program/) | 346.3 | Nov 24, 2026 | +0.21 pp |
| [Rocket Lab](https://www.nasa.gov/news-release/nasa-selects-first-vendors-for-space-weather-constellation/) | 121.4 | Dec 9, 2026 | +0.35 pp |

The study uses the modification timestamp of the first archived NASA version and the matched headline's update time. It queries the Alpaca ticker archive from 24 hours before publication to 48 hours after modification. Matching requires issuer, project and award language. No match can mean limited coverage or different wording. These timestamps cannot establish actual delivery times or the first public disclosure. The releases were captured locally after all three outcomes.

Returns use the first regular open at least 15 minutes after modification through that session's close. Stock trades pay 10 basis points per fill against gross SPY. The calculation excludes after-hours moves and any remaining same-day session after a midday announcement. Other news may explain returns. Cases and matching terms were chosen after inspecting coverage. No trade rule follows from this sample.

Run `python -m finance_ai.nasa_timing` with the original three event versions in the local ledger and Alpaca data access. The command reads the ledger without writing to it and saves evidence in the ignored research directory. It does not place orders.

### Opening window scheduling

While the trial is active, the continuous worker uses the broker's next opening or the calendar opening validated by the trial. Starting five minutes before the open and ending at the configured entry cutoff, it subtracts elapsed cycle time from the normal polling delay, subject to a 15-second sleep floor. A 44-second cycle with a 60-second setting leaves 16 seconds of idle time. The worker still runs one cycle at a time. Provider polling limits, execution gates, order caps, broker reconciliation and the trial plan stay unchanged.

Cycle output includes elapsed and planned sleep seconds under `cadence` for active checks. Missing opening times and trial errors retain normal polling. Slow requests can still delay a check. A sleeping PC cannot run the worker.

A local scheduling simulation rotated through 50 recorded complete cycles under ten minutes from the latest twelve worker logs, starting four minutes before the open. With the recorded time to reach the trial held fixed, median checks in minutes 5 through 15 increased from six to nine. Shorter waits may change provider availability and cycle duration. These are simulated checks, not order or fill counts.

### Were DBC and SPY quotes usable together?

The current paper candidate motivated a retrospective IEX quote check. Run `python -m finance_ai.opening_quotes` with Alpaca historical access. The script samples the last quote strictly before each second from 09:35:00 through 09:44:59 Eastern and applies the trial's quote validation to each symbol. The 15-second age limit and 15 basis point spread limit remain unchanged.

| December 2026 | Both usable / 600 | Both usable twice, five seconds apart / 595 |
| --- | ---: | ---: |
| 9 | 592 | 580 |
| 10 | 598 | 591 |
| 11 | 596 | 587 |
| 14 | 600 | 595 |
| 15 | 600 | 595 |

Of 2,961 initially valid pairs with room for another check, 13 failed five seconds later. All individual failures were excessive spreads. Keep checking both legs at execution. The second check is a sensitivity scenario. The replay uses exchange timestamps, omits network delay and cannot establish fill availability, actual execution prices or future pass rates. Consecutive observations overlap. The two funds were selected after the sample period, so this is an execution diagnostic only.

#### Delayed buy sensitivity

Run `python -m finance_ai.opening_quotes --through 2026-12-16` for the five sessions ending December 16. Across 2,975 overlapping starting seconds, both legs passed at the start and five seconds later in 2,955 cases. Compare the later ask with the initial midpoint on those pairs. DBC exceeded 10 basis points in zero cases and SPY in 44 (1.49%). The daily 95th percentile ranged from 5.07 to 5.27 basis points for DBC and 7.79 to 8.67 for SPY. This includes price movement and the spread. It excludes failed checks and does not model fills. Keep the same cost assumption for both legs and measure actual paper execution separately. No evidence of predictive advantage follows from this comparison.

### Separating entry effects from later performance

The paper dashboard retains the original comparison from equal starting budgets. After the first completed decision, it verifies the stored holdings before accepting a shared valuation. This excludes a pretrade cash mark even if its timestamp matches a fill. For an intentional cash decision only the SPY control requires a purchase.

The entry panel reports the interval between the recorded entry fill times and the difference at the first shared valuation. That initial gap can include costs, execution prices and subsequent moves before the mark. It cannot isolate slippage. Once a later valuation exists, the panel also compares each leg's return starting from its own first shared value. The denominators differ, so these two differences are not additive. Neither measure includes distributions.

### Does a fading leader warrant skipping entry?

The [predeclared diagnostic](../config/fading_leader_v1.json) looked for a positive 126-session winner with losses over both 63 and 21 sessions. The December 15, 2026 snapshot met that definition. This question was chosen after observing the current setup. The model and existing trial remain unchanged.

In adjusted SIP data from January 2016 through December 15, 2026, the broader pattern occurred on 139 closes. Of these, 127 had complete outcomes and 17 remained after removing overlapping holding sessions. The median net return was +1.78% and the median difference from SPY was +1.20 percentage points. Neither this sample nor the narrower groups reached the 20-window minimum.

DBC was the sole positive fund and met both decline conditions on 35 dates. Six lacked complete outcomes. The 29 remaining dates yielded just three distinct windows, all during the same 2022 market episode.

| Signal close | Next open through 21st close | DBC | SPY |
| --- | --- | ---: | ---: |
| July 5, 2022 | July 6 to Aug 3 | +1.14% | +8.25% |
| Aug 5, 2022 | Aug 8 to Sep 6 | +1.28% | −6.09% |
| Sep 13, 2022 | Sep 14 to Oct 12 | −1.67% | −9.42% |

Each side pays 10 basis points per fill. Cash earns zero. Nonoverlap is enforced separately within each group. Results cannot establish a reliable reason to skip or favor DBC. Run `python -m finance_ai.fading_leader` to reproduce the study with Alpaca data access. The local report identifier is `dc343e16a460fa39`.

### FOMC calendar integrity

The observer reads the [Federal Reserve meeting calendar](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) by year and uses the final day of each regular meeting. The scheduled 2 p.m. Eastern release is an assumption. Minutes publication dates, historical panels and footnotes do not create decision events. The next year's calendar is included when present. The parser expects eight distinct regular meetings per listed year and reports a schedule error on unexpected counts. Emergency decisions require separate observation.

A December 2026 audit found 86 extra 2026 dates from the former parser. The local refresh retained these entries as superseded, excluding them from upcoming dates and new matches. One older task-force announcement had previously matched an incorrect date and received no action. Historical event versions keep their original metadata. Exclude superseded links when studying old event timing.

### Economic releases across the year boundary

The BEA adapter reads the [agency calendar subscription](https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics) and retains the agency UID so changed dates can replace prior upcoming entries. The BLS adapter uses the [national feed](https://www.bls.gov/schedule/news_release/bls.ics) and supplements missing January coverage from the [monthly schedule](https://www.bls.gov/schedule/2027/01_sched.htm) during December and January. Provisional January entries are retired when the national calendar covers jobs, CPI and PPI. The fallback can be incomplete and depends on the agency's page layout.

UTC timestamps remain UTC. Eastern timestamps use the local daylight-saving rules. Date-only entries are skipped because their release time is unknown. The calendar provides expected timing only. It does not predict the actual release or direct any trade.

### Commercial crude inventories

The paper dashboard shows [EIA weekly commercial crude stocks excluding the strategic reserve](https://ir.eia.gov/wpsr/psw00.json). The collector checks after the trial stage at most once every five minutes. A failed request withholds inventory context without changing trading eligibility. The first observed payload for each week is stored under `research_runs/eia-inventory-v1`. Preserve this directory during a host handoff.

The collector subtracts the preceding seven-day value and converts thousand barrels to millions. It compares the change with the median of five changes ending within three days of the corresponding seasonal date in prior years. It rejects missing, suppressed or ambiguous observations. Release timestamps use [Eastern time](https://www.eia.gov/petroleum/supply/weekly/schedule.php). Reports older than nine days are marked stale. The dashboard flags changes relative to the first saved calculation.

The report released December 9 for the week ending December 4, 2026 showed a 2.361 million barrel increase versus a seasonal median decline of 1.812 million. The first local capture was almost seven days after release. This is a historical comparison, with no consensus estimate or evidence of predictive value. It cannot trigger an order.

### Forward inventory test

The [study plan](../config/eia_dbc_intraday_v1.json) was stored before the December 16, 2026 report. Only the first archived snapshot for each week qualifies. Reports observed more than 15 minutes after publication, exact seasonal ties and older releases are excluded. A missed report with no snapshot cannot be counted as an exclusion. Subsequent revisions do not replace the original signal.

Entry is the next whole minute after local observation plus 15 minutes. The study compares a hypothetical DBC purchase held for one hour with gross SPY over the same minutes. It deducts 10 basis points per DBC fill. A negative return difference counts as directionally correct for an above-seasonal build, a positive one for a below-seasonal change. This does not model a short trade. Both endpoints must be available in the same regular session, and delayed SIP prices are checked only after another 16 minutes.

The worker checks one unscored snapshot per refresh, newest first. Missing prices keep the study incomplete. Each score is linked to its original observation and plan by hash. The dashboard displays the group counts and results separately from the broker trial. The screen needs 30 observations with at least 10 in each group, the expected signs for both means and more than half correct in each. Even a pass is descriptive only.

### Inventory direction and costs

Before any qualifying report, we added a separate gross price-direction check to the original inventory screen. DBC bears two modeled trading costs while SPY is gross. This can make a small positive relative move look negative. The dashboard now counts correct directions before costs and shows both mean gaps. A descriptive pass needs both screens to succeed. A tie receives no directional credit. The worker recomputes net excess from saved endpoint prices when reading each score.

Run `python -m finance_ai.inventory_cost_audit` for a read-only check of eight Wednesdays ending December 9, 2026. The window runs from the 10:46 Eastern minute open through the 11:45 minute close, regardless of actual announcement times. Five dates had both required endpoints. October 28, November 11 and November 25 lacked a usable endpoint. On December 9 the DBC gap changed from +0.101 percentage points gross to −0.098 after costs. This diagnostic uses no inventory labels, measures no trading skill and contributes zero forward observations.

### Separate inventory quote comparison

The [quote plan](../config/eia_paired_quotes_v1.json) covers every eligible first observation, including weeks with complete trade bars. Both funds use the last SIP quote strictly before each endpoint. The collector rejects nonpositive sizes, crossed prices, spreads over 15 basis points, quotes older than 15 seconds and timestamp differences over 10 seconds. The dashboard reports the difference in midpoint returns and the difference when each fund buys at the displayed ask and sells at the displayed bid. Displayed prices cannot establish fills. No additional hypothetical costs apply to these two diagnostics.

The collector stores results separately in `research_runs/eia-paired-quotes-v1`. Keep this directory during host migration. Missing primary bars still prevent a complete primary result.

Run `python -m finance_ai.inventory_quotes` to repeat the eight Wednesday coverage checks without labels or forward writes. All eight quote windows were usable. The three dates with missing trade endpoints had the following differences in percentage points.

| 2026 date | Midpoint gap | Ask to bid gap |
| --- | ---: | ---: |
| October 28 | −0.116 | −0.141 |
| November 11 | −0.273 | −0.303 |
| November 25 | +0.031 | +0.004 |

Raw DBC trade queries showed 77, 28 and 11 shares traded in those three opening minutes respectively. The November 25 final minute had no reported trades. SPY had all 60 minute bars on each of the three dates. These coverage checks do not measure predictive performance.

## Missed opening window diagnostic

Run from the project root with paper credentials and an existing private forecast archive.

```sh
python -m finance_ai.opening_comparison research_runs/cross-market-shadow-v1/2026-12-15.json
```

This read-only check uses the next session's historical SIP asks six minutes after open and bids at noon Eastern. It requires a matching forecast checksum, a recorded observation before open, consecutive broker sessions and synchronized quotes within trial limits. Cash selections are unsupported. The archive timestamp is local evidence, not independent certification.

On December 16, 2026, the archived momentum pick DBC returned -0.315%, the experimental IEF pick -0.087% and SPY +0.090% on this basis. These hypothetical returns include the displayed spread and exclude fees, additional slippage and modeled paper costs. The interval was chosen after the missed window. It cannot establish 21-session performance or substitute for broker fills. No result enters the trial ledger or changes the strategy.

## Analyst price targets

The prospective price target study asks whether returns after explicit analyst target increases exceed those after cuts. Compare each direction with SPY separately within each delay group. Keep the original issuer and rating studies unchanged.

- Only new single-tag stories naming that issuer in the target action qualify. An adjustment without direction requires positive, unequal dollar amounts in new then old order. Conflicting directions and revisions are excluded.
- Group by time from publication to local recording. Timely covers up to 15 minutes. Delayed covers over 15 minutes through six hours. A delay may reflect local downtime.
- Keep the first qualifying target per issuer and session across both groups. Allow at least 15 minutes after local recording before the eligible open. Measure long stock open-to-close after 10 basis points per side against gross SPY. A negative result after a cut is a loss on the stock.
- The same story can qualify for other studies. Shared dates and issuers limit independence. Archived parser examples are excluded from prospective scoring. No automatic orders or changes to paper allocations.

### Retrospective target screen

Run `python -m finance_ai.target_screen` with Alpaca paper data access. Local news and price snapshots remain in the ignored research directory. This reads historical vendor records, never the prospective trial ledger.

The November 1 through December 10, 2026 UTC query returned 1,380 news rows for the configured issuer list. Assume availability six hours after creation, exclude missing update times and updates outside that interval, then allow 15 more minutes before the next eligible open. Keep the first qualifying change per stock and session. Measure long open-to-close returns using adjusted daily bars, charging the stock 10 basis points per side versus gross SPY. Average stocks within a date, then weight each date equally.

| Change | Stock sessions | Dates | Dates beating SPY | Mean excess |
| --- | ---: | ---: | ---: | ---: |
| Increase | 39 | 22 | 11 | -0.3593 pp |
| Cut | 14 | 11 | 6 | -0.0071 pp |

On eight shared dates increases beat cuts once, averaging -0.3047 percentage points relative to cuts. This screen does not support buying increases. Eight matched dates are too few to justify reversing the rule. The delay is simulated, the vendor archive can contain revisions, the issuer list is selected and the parser was informed by recent headlines. No paper performance or independent validation is implied.

### Annual guidance headlines

A separate forward study tracks explicit annual financial guidance increases and decreases, including headlines that lead with quarterly results. The original issuer classification stays frozen. The parser recognized five increases across three issuers in the 1,380-story development sample. These examples informed the wording and do not count as forecasts.

Only first-seen single-issuer articles qualify. Separate local recordings within 15 minutes of publication from those over 15 minutes through six hours. Suppress the same direction for seven days after recording, with a reversal allowed. Score only the first qualifying report per issuer and entry session. The cooldown can suppress distinct events. Publication can lag a company announcement, so this measures reaction to observed coverage. It cannot establish the original event time.

Compare each group's long return with gross SPY from the first regular open at least 15 minutes after recording through that close, charging 10 basis points per stock fill. No orders or historical backfill.

### Intraday momentum sensitivity

Run `python -m finance_ai.intraday_sensitivity` during the regular session with Alpaca paper access. This read-only diagnostic uses the last common completed minute of adjusted SIP trades within five minutes of a cutoff delayed by 16 minutes. It requires all 23 funds and does not substitute the latest available price for a missing minute. No trial or forecast records are written.

The hypothetical close replaces today's price with the common minute close. For the leading fund, the roll effect advances the 126-session starting price by one session while holding yesterday's close fixed. The price effect then substitutes the observed minute close. The two changes plus the prior score equal the provisional score. The boundary is the price move to tie the higher of zero and the next best score, holding other prices fixed. A tie at zero produces cash. Positive ties follow the existing alphabetical rule. This is a sensitivity calculation, not a prediction of the closing price.

### Broad rallies below trend

Run `python -m finance_ai.breadth_rally` with the breadth-credit panel. Of 97 eligible closes with zero of nine sectors above their 50-session averages, 19 had all nine higher than the preceding close. Selecting the earliest match and skipping overlapping 21-session windows left seven observations in January 2016 through October 2026. Each position enters at the next open and exits at the 21st close with 10 basis points per fill on both strategies. Cash earns zero.

SPY gained in six of seven windows with a median return of +7.39%. The March 2, 2020 signal preceded a 16.52% SPY loss. Momentum beat SPY three times with a median paired gap of -3.39 percentage points. The experimental model won twice with a median gap of -6.81 points. Only one momentum selection was DBC. This small retrospective subset was motivated by an intraday observation. A close can differ from that observation. No rule change follows.

### Commodity weakness and the DBC signal

At the December 16 close, DBC had a positive 126-session return (+3.25%) but USO, DBA and DBB had lost 5.49%, 2.31% and 9.58% over 21 sessions. These are proxies for different commodity markets. They do not replicate DBC holdings.

Run `python -m finance_ai.commodity_weakness` after building the breadth-credit panel. Replace DBC with SPY only when the frozen rule selects DBC and all three proxies have strictly negative 21-session returns. Rebalance at the next open on each of 21 staggered monthly schedules with 10 bp per fill including liquidation.

| Period | Median modified return | Median original return | Median SPY return | Modified wins vs SPY |
| --- | ---: | ---: | ---: | ---: |
| 2017 through October 2026 | +186.85% | +178.73% | +285.86% | 0/21 |
| 2017 through 2023 | +67.32% | +61.67% | +134.99% | 0/21 |
| 2024 through October 2026 | +75.50% | +75.50% | +63.09% | 14/21 |

The modified rule beat the original on 15 full-period schedules. Only four schedules changed in the recent period. The schedules share market history. Separately, 40 qualifying closes with complete forward coverage gave six nonoverlapping next-open to 21st-close windows. SPY beat DBC three times with a median spread of +0.19 percentage points and a range of -11.10 to +16.28 points. The current pattern motivated this retrospective test. The result does not justify a switch in the paper trial.

### Does the eight-fund timing rule add value?

Run `python -m finance_ai.timing_control` on the cached breadth-credit panel. For each of 21 starts, retain only complete 21-session blocks and rotate the realized sequence of holdings by every possible nonzero whole-block offset. This preserves time in each fund and cash. These comparisons use future information and are diagnostic only. The unshifted replay must reproduce the original simulator's return and fill count. Charge 10 basis points per buy or sale, including final liquidation. Exclude partial ending blocks from SPY too, so totals differ from the full-calendar replay.

| Period | Median momentum | Median SPY | Starts beating SPY | Starts beating median shift with same fill count | Median paired edge vs same-fill shifts |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2017 through October 2026 | +180.63% | +292.97% | 1/21 | 13/21 | +11.52 pp |
| 2017 through 2023 | +55.87% | +131.83% | 0/21 | 7/21 | -6.70 pp |
| 2024 through October 2026 | +78.39% | +66.23% | 13/21 | 14/21 | +5.65 pp |

Across all shifts, the median full-period start beat 53.04% of alternatives. Restricting to equal trade counts is a sensitivity check. The schedules overlap and shifts can connect different market regimes, so the fractions are descriptive. Recent timing performance has not been consistent across periods. No changes to the forward trial.

### Reported public support

The news worker records a starting event-version ID and time on first activation. Only later, first-version secondary headlines with a new HTTPS URL and a named subject can enter this study. Require a provider timestamp no more than six hours before classification and no later than local receipt. The GDELT time describes indexing and can lag publication. An attributed statement is an unverified headline, not proof of a trade.

Group support for companies, executives and shares separately. Score only the first match per symbol and session across groups. Allow 15 minutes from local classification to the first eligible regular open. Measure long stock return to that close after 10 basis points per side against gross SPY. Shared dates, syndicated coverage and selection of examples limit interpretation. The dashboard shows results under Watchlist news after qualifying reports arrive. No order changes or retroactive calls.

## SEC ownership disclosures

The prospective headline study compares original Schedule 13D and Schedule 13G subject filings separately against SPY. Neither form alone establishes buying intent. The local baseline began at 03:18 UTC on December 17, 2026. Earlier records stay excluded. The research worker cannot submit orders through this study.

To enable on a new installation, save the [SEC ticker file](https://www.sec.gov/files/company_tickers.json) as `data/ownership_tickers.json` beside the event database. The first cycle establishes a cursor. Missing files disable this cohort. The snapshot is static, so new listings or ticker changes may be missed or misidentified.

Only first-version primary SEC subject entries with matching archive CIK and accession paths qualify. Require a unique issuer-to-ticker mapping in both directions, publication before or at retrieval and at most six hours to local recording. Exclude amendments and repeated URLs. The first qualifying filing per symbol across both cohorts gets the first session opening at least 15 minutes after recording. Measure the subject stock from open to close with 10 basis points per side against gross SPY. A missing price stays unscored. When headline research is enabled, the worker commits the SEC and public-statement observations separately before requesting market news. A news outage still allows calendar assignment and pricing if those services are available. The worker reports local source failures separately under `local_errors`.

## Partial rebounds and historical neighbors

The December 16, 2026 archive showed six of nine sectors up but none above their 50-session average. The diagnostic uses both counts, 5- and 21-session SPY returns and the 21-session HYG/LQD ratio change. At each 21-session decision, scale distances by the standard deviations of completed observations only. After 36 completed windows, pick the highest median next-open to 21st-close return among SPY, DBC and IEF across the 12 nearest past observations. These assets were selected after seeing the current disagreement. This is exploratory and uses one starting date.

The archived December 16 case favored SPY. Neighbor medians were +3.79% for SPY, +0.86% for DBC and +0.36% for IEF. These sample summaries do not estimate the probability of a rebound.

**Rejected.** From March 19, 2019 through October 22, 2026, 91 round trips compounded to +158.84% at 10 basis points per side versus +181.21% for gross SPY over identical intervals. A follow-up carrying positions overnight and switching at the next open only on 38 target changes returned +146.42% versus +200.65% for uninterrupted gross SPY. At 30 basis points per side the two strategies returned +79.87% and +110.83%. No change to paper orders.

Run `python -m finance_ai.sector_neighbors research_runs/cross-market-shadow-v1/2026-12-16.json` with the private archive and breadth panel. The local report is `neighbors-f0f71b696ad28c5d.json`.

## Catching up on watchlist news

The worker reads at most three pages of 50 stories from [Alpaca news](https://docs.alpaca.markets/us/reference/news-3), newest update first. It stops at the last completed poll's leading article and update timestamp, the six-hour cutoff or the end of the feed. Each page keeps its own receipt time. Original publication time still determines freshness.

A failed additional request, repeated token or page limit leaves the previous boundary in place and shows a coverage warning. Saved pages survive retries. More than 150 recent records or changes in ordering during retrieval can leave gaps. An overlap is a stopping rule, not proof of complete coverage.

## Sector comparison for news

Before the December 17 session, the study added a secondary comparison to [sector funds](https://www.ssga.com/us/en/individual/capabilities/equities/sector-investing/sector-and-industry-etfs). SPY remains the primary control. The dashboard shows the mean difference between the saved net stock return and gross sector open-to-close return on the same day. Results include only paired observations. A stock may itself contribute to its sector fund, so this difference cannot isolate the effect of a headline.

The fixed research mapping covers XLK (AAPL MSFT NVDA AMD), XLE (XOM CVX), XLP (WMT COST KO PEP), XLF (JPM MA V), XLI (LMT CAT UPS), XLV (ABBV PFE UNH), XLY (AMZN HD) and XLC (DIS). The worker checks one eligible pair per cycle with up to five attempts. Missing sector prices leave SPY results intact. No sector comparison triggers orders.

## Import and export price release days

The [BLS schedule](https://www.bls.gov/schedule/news_release/ximpim.htm) listed December 17, 2026 before the next paper window. We used [archived publication dates](https://www.bls.gov/bls/news-release/ximpim.htm) to check whether the date alone offered a reason to change the DBC entry. Run `python -m finance_ai.import_prices` with the breadth study price panel. The first run caches the archive in `research_runs/ximpim.html`.

Of 129 dates in the price panel, 122 had a prior session and at least three nonrelease controls on the same weekday one to four weeks earlier. DBC paid 10 basis points at both open and close against gross SPY. The paired column subtracts each event's mean control excess with identical costs.

| Release period | DBC wins | Mean excess vs SPY | Paired difference |
| --- | ---: | ---: | ---: |
| February 2016 through 2022 | 27/81 | -0.330 pp | -0.043 pp |
| 2023 through October 2026 | 19/41 | -0.077 pp | +0.093 pp |
| Combined | 46/122 | -0.245 pp | +0.003 pp |

The median increase in absolute overnight DBC minus SPY movement over the median control was 0.057 percentage points overall and 0.001 in the later period. No date-based adjustment was adopted. This retrospective screen uses actual publication dates, without reconstructing schedule revisions, measuring economic surprises or simulating the paper strategy's 21-session holding period. Other announcements can coincide and controls can overlap.

## Direction of the reported import price change

Run `python -m finance_ai.import_direction` to parse individual [archived BLS releases](https://www.bls.gov/bls/news-release/ximpim.htm). The opening text must show the matching release date, 8:30 a.m. Eastern time and a signed monthly move for the reference month. Of 129 dates in the historical panel, 115 qualified. Fourteen were excluded, including unchanged readings, a two-month comparison and unsupported formats. Archived pages may include corrections. The test measures the reported direction without any consensus estimate.

| Period | Monthly direction | DBC wins | Mean excess | Median excess |
| --- | --- | ---: | ---: | ---: |
| 2016 through 2022 | Higher | 21/51 | -0.201 pp | -0.147 pp |
| 2016 through 2022 | Lower | 8/26 | -0.426 pp | -0.441 pp |
| 2023 through October 2026 | Higher | 13/26 | +0.093 pp | +0.053 pp |
| 2023 through October 2026 | Lower | 4/12 | -0.486 pp | -0.482 pp |

DBC open-to-close returns pay 10 basis points per side against gross SPY. The later higher-price group's mean falls to +0.001 percentage points without its best day. The groups differ in both periods but the absolute trading result is fragile. This exploratory comparison does not alter the paper trial.

The trial dashboard shows the latest reference month and its first locally seen monthly change from the BLS indicator feed. The local archive may begin after revisions and can lag publication. The display does not assume the reading was available at the scheduled time.

## Sensitivity to a single session

Replace one close-to-close return with zero across all eight candidates and repeat for each of the 126 sessions. The December 16 archive kept DBC in 125 scenarios. Removing August 10 changed the leader to IEF. This measures dependence on particular observations and has no probability interpretation.

Run `python -m finance_ai.momentum_sensitivity` with the breadth study panel. At each 21-session decision, the experimental filter substitutes SPY for a noncash, non-SPY pick if any omission changes the ranking winner. Execute changes at the next open, carry unchanged positions and liquidate on October 30, 2026. The first of 21 staggered starts entered July 6, 2016. Median cumulative returns include costs on every side including SPY.

| Cost per side | Original | Filter | SPY | Filter beats original | Filter beats SPY |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10 bp | 185.46% | 266.94% | 308.37% | 19/21 | 6/21 |
| 30 bp | 139.76% | 195.66% | 306.74% | 18/21 | 0/21 |

The schedules overlap and the panel has been explored previously. Higher SPY exposure alone may explain the improvement over momentum. Keep the filter out of the paper strategy.

### Did the sensitivity filter time its SPY switches well?

Run `python -m finance_ai.momentum_timing_control`. For each of the 21 starts above, swap the SPY substitution between two 21-session intervals with the same original asset. Preserve the number of transitions and keep cash, original SPY choices and the last interval fixed. This holds exposure counts and trading frequency constant. At 10 bp per side, the original timing beat the median matched schedule in only 4 of 21 starts.

| Seed plus start offset | Distinct controls per start | Median cumulative gap to matched median | Median fraction beaten |
| --- | ---: | ---: | ---: |
| 20261216 | 496 to 500 | -25.28 pp | 41.0% |
| 20271216 | 499 to 500 | -39.36 pp | 32.6% |

Each run used 2,000 initial swap proposals then sampled every 100 proposals for 500 paths per start. The paths are dependent and local swaps may not reach every feasible schedule. The spread between seeds illustrates uncertainty in the size of the gap. The controls use retrospective exposure counts and cannot be traded prospectively. The improvement over the original rule gives little evidence of useful timing once allocation differences are removed.

## Equal-weight leadership

Run `python -m finance_ai.leadership_rotation`. Every 21 sessions, choose RSP when the RSP/SPY adjusted close ratio has risen over 63 sessions and QQQ otherwise. Switch at the following open, retain unchanged positions and sell at the final close. The fixed mix starts half in each and drifts. Each period restarts independently. Results are median cumulative returns across 21 overlapping start offsets with 10 bp per side on every portfolio.

| Period | Rotation | SPY | RSP | QQQ | Fixed mix | Rotation beats SPY |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2017 through 2022 | 113.13% | 86.24% | 78.33% | 126.42% | 102.39% | 21/21 |
| 2023 through Dec 16, 2026 | 44.67% | 83.97% | 50.23% | 134.20% | 91.77% | 0/21 |
| Full period | 216.23% | 255.45% | 180.75% | 454.97% | 317.88% | 5/21 |

**Rejected.** At 30 bp the full-period rotation beat SPY in zero schedules. On December 16, RSP had declined 1.67% over 63 sessions despite a 7.45% rise in the RSP/SPY ratio. Relative leadership can arise while both funds lose money. QQQ is an imperfect proxy for large-company leadership because its exposures also differ by industry. Data digest for 2,755 aligned adjusted SIP sessions including warmup is `7a0725505471cdc589dbdbeb12cc3af4b0052bbd67cab15f510cd06223e811e7`.

## Fixed allocations with matched QQQ exposure

Run `python -m finance_ai.leadership_mix`. Starting January 3, 2017 and ending December 16, 2026, one uninterrupted 50/50 SPY and QQQ allocation returned 364.98% with a 30.68% maximum closing drawdown. RSP and QQQ returned 327.58% with a 32.50% drawdown. SPY returned 257.81% with a 33.79% drawdown. QQQ alone returned 472.15% with a 35.00% drawdown. Each fund pays 10 bp on purchase and sale. Initial weights drift. These single-start results differ from the staggered medians above.

The RSP mix beat the SPY mix in just 17 of 39 full, separate 63-session windows. QQQ exposure accounts for the advantage over SPY in the full-period comparison. The historical choice of funds is retrospective.

The [forward plan](../config/leadership_mix_forward_v1.json) fixes the primary comparison at 50/50 SPY and QQQ versus SPY. It also reports RSP and QQQ together and the individual funds. The local registration digest is `aff4c09a3860d7699951b4440e1ebe4b8c425b961cbaf1af4cee5efa0cef2bd2`. The scheduled measurement runs from the December 17, 2026 open through the March 19, 2027 close, independent of whether the paper worker gets a fill. Run `python -m finance_ai.leadership_forward` on the registered installation to evaluate through the last eligible close. The local worker automatically evaluates the registered comparison from 16 minutes after each close and catches up through the latest eligible session after downtime. The dashboard shows adjusted SIP returns and drawdowns separately from paper fills. A changed broker calendar or registration prevents new measurements. The comparison sends no orders. It cannot establish persistent outperformance.

### Does market exposure explain the SPY and QQQ result?

Run `python -m finance_ai.leadership_beta`. Estimate QQQ beta versus SPY from the 126 daily close returns before each 63-session window. Average that estimate with one for the starting mix. Scale only the side with higher beta down to the lower estimate, leaving the remainder in zero-yield cash. No leverage or intraperiod adjustments. Charge both invested sides 10 bp each way. This matches estimated initial exposure only. Realized risk can differ.

Across 39 separate windows beginning January 3, 2017 and ending October 12, 2026, the mean mix advantage fell from 0.779 to 0.460 percentage points per window after matching. The adjusted mix won 21 times and had a median advantage of 0.229 points. In the 11 windows where SPY lost money, it won five times.

Shifting the start by 0 through 62 sessions gave 63 overlapping schedules. The median of their mean adjusted advantages was 0.306 points. Omitting every window touching 2020 reduced it to 0.033 points, with only 35 schedules positive. Omitting any other single year left all 63 positive. This sensitivity weakens the case for persistent excess performance.

The December 16, 2026 trailing estimate of 1.261 would leave 79.33% invested in the mix for this diagnostic. The registered forward comparison keeps its original weights and the paper worker does not use these estimates to size orders.

## Public-official search coverage

The Market-Moving Statements adapter starts with its general business and policy query. At the first eligible poll at least five minutes later, it substitutes a search for Trump or congressional titles alongside direct support language. The next targeted search is due at least five minutes after that attempt. Both queries use the same provider cooldowns and at most 75 articles per poll. The worker restores search deadlines from up to twelve recent labeled attempts on restart. With no labeled history, the timers start on the first poll. A targeted poll replaces a general poll, so fast-moving stories can still fall between polls.

In a December 16 local retrieval check, the focused RSS fallback returned 75 headlines. Of those, 71 used support-related verbs and zero passed the existing company, executive or stock endorsement classifier. This checks query coverage only. Statements are secondary reports, do not establish ownership and cannot trigger orders. The forward study retains its original timing and matching rules.

### DOE financing pilot

The public official monitor scans the DOE newsroom on demand. The headline worker checks saved releases automatically. This exploratory case was selected after seeing the [Fervo conditional commitment](https://www.energy.gov/articles/energy-department-announces-43-billion-loan-fervo-energy-worlds-largest-enhanced). The [SEC issuer record](https://www.sec.gov/edgar/browse/?CIK=1853868) identifies FRVO. The amount is a ceiling. No disbursement is inferred.

Only the reviewed digest of the first saved version qualifies. Registration must occur within 24 hours of publication and at or after local receipt. The first session opening at least 15 minutes after registration supplies both entry prices. Compare FRVO open to close after 10 basis points per side with gross SPY over the same interval. The worker waits at least 16 minutes after close for daily data. The headline scorecard tracks this case separately. No paper order is sent. One handpicked observation cannot establish a repeatable advantage.

### Opening update to momentum

Run `python -m finance_ai.overnight_rank` with the breadth panel available. Hold the original 126-session starting prices fixed and update the numerator with the following open. Execute both variants and SPY at the following session's close (the same day as the observed open). Charge both sides of each rotation and liquidate at the final close. This deliberately differs from the paper entry window to avoid assuming a fill at the opening price used to decide. The 21 overlapping rebalance schedules are sensitivity checks.

| Earliest entry through October 30, 2026 | Cost per side | Median changes | Schedules beating frozen | Median cumulative gap vs frozen | Schedules beating SPY | Median cumulative gap vs SPY |
|---|---:|---:|---:|---:|---:|---:|
| July 6, 2016 | 10 bp | 4 | 11 | +0.71 pp | 0 | -145.97 pp |
| July 6, 2016 | 30 bp | 4 | 10 | -0.50 pp | 0 | -183.17 pp |
| November 30, 2021 | 10 bp | 1 | 10 | 0.00 pp | 21 | +50.25 pp |
| November 30, 2021 | 30 bp | 1 | 10 | 0.00 pp | 21 | +37.14 pp |

Rejected. The advantage over the frozen ranking is inconsistent and later performance against SPY is shared with the existing strategy. The dashboard separately applies each historical overnight return vector to the latest closing scores. On December 16, 2026, two of 180 scenarios switched DBC to IEF. This describes sensitivity only.

### Dependence on exceptional holdings

Run `python -m finance_ai.momentum_concentration`. This checks the frozen ranking with the close fills used in the opening-update experiment. It merges consecutive decisions holding the same fund or cash, then neutralizes the largest positive gross contribution relative to SPY across one uninterrupted holding. Costs remain unchanged. The DBC check instead neutralizes every DBC interval. Each of 126 net results reconciles to the original close replay, including liquidation.

| Earliest entry through October 30, 2026 | Cost per side | Beat SPY out of 21 | After neutralizing best holding | After neutralizing DBC |
|---|---:|---:|---:|---:|
| July 6, 2016 | 10 bp | 0 | 0 | 0 |
| July 6, 2016 | 30 bp | 0 | 0 | 0 |
| November 30, 2021 | 10 bp | 21 | 8 | 13 |
| November 30, 2021 | 30 bp | 21 | 4 | 13 |
| January 3, 2023 | 10 bp | 14 | 3 | 17 |
| January 3, 2023 | 30 bp | 11 | 2 | 15 |

For the November 2021 starts, DBC in 2022 was the strongest holding on 17 schedules. The remaining four favored GLD. At 10 bp per side, average cumulative log wealth relative to SPY times 100 was +29.07. Intervals where SPY fell or stayed flat contributed +58.84, rising intervals contributed -26.38 and differential costs contributed -3.39. These are additive log contributions. They do not measure peak-to-trough drawdowns.

After seeing the concentration in 2022, we checked the January 2023 starts. GLD supplied the strongest holding on 20 schedules. DBC contributed -5.95 and GLD +25.85 on the same log scale before costs. These overlapping schedules share market episodes. The best holding and market direction are known only in hindsight. This diagnostic offers no basis for excluding DBC, favoring GLD or changing paper orders.

### Three-fund momentum basket

Run `python -m finance_ai.momentum_basket`. Rank eight funds by trailing 126-session return at the previous close. Rebalance at the next open every 21 sessions. Each of the first three positive names gets one-third of wealth after costs. Unfilled slots earn zero. Charge net dollar trades, liquidate at the final close and compare against SPY and the original single selection. The single-slot calculation reproduced the original simulator's liquidated wealth and drawdown across all 126 comparisons.

Medians across 21 overlapping starts per period. Each cell shows cumulative return and maximum close-based drawdown. The final date is October 30, 2026.

| Period | Cost per side | Basket | Single | SPY | Basket beats single | Basket beats SPY |
|---|---:|---:|---:|---:|---:|---:|
| 2017–2026 | 10 bp | 184.80% / -29.32% | 178.73% / -36.92% | 285.86% / -33.79% | 12 | 0 |
| 2017–2026 | 30 bp | 157.87% / -30.91% | 135.32% / -39.58% | 284.32% / -33.79% | 15 | 0 |
| 2017–2022 | 10 bp | 56.75% / -29.32% | 23.91% / -36.92% | 86.24% / -33.79% | 21 | 0 |
| 2017–2022 | 30 bp | 47.75% / -30.91% | 12.12% / -39.58% | 85.49% / -33.79% | 21 | 0 |
| 2023–2026 | 10 bp | 74.21% / -12.52% | 112.85% / -26.53% | 99.71% / -18.75% | 2 | 0 |
| 2023–2026 | 30 bp | 68.28% / -12.75% | 98.07% / -27.12% | 98.91% / -18.75% | 4 | 0 |

Replace one continuously held fund's returns with SPY over the same intervals, keeping other weights and proportional cost drag fixed. The median largest positive contribution in log wealth times 100 fell from 28.58 to 13.95 over the full period. Holding cash when fewer than three qualify can also reduce risk. The basket failed the SPY return comparison in every period. No change to paper orders.

### Credit confirmation for equity declines

Run `python -m finance_ai.credit_confirmation`. Stay in SPY unless both SPY and HYG/LQD fell over the preceding 21 sessions, then use the 126-session momentum choice. The same fallback applies to each single-signal control. HYG/LQD also reflects differences in interest-rate exposure. Use the following open, 21-session rebalancing, terminal liquidation and 21 staggered starts. Each period restarts independently. The screen requires 14 wins against each of SPY and the equity-only signal plus median drawdown no worse than SPY in every period. All windows use previously explored data.

Median cumulative returns through October 30, 2026 where applicable. Win counts compare the combined rule with each control on paired starts.

| Period | Cost per side | Both | Equity only | Credit only | SPY | Wins vs SPY | Wins vs equity | Median drawdown both / SPY |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2017–2026 | 10 bp | 199.89% | 234.44% | 138.46% | 285.86% | 2 | 8 | -33.72% / -33.79% |
| 2017–2022 | 10 bp | 43.50% | 55.35% | 12.19% | 86.24% | 0 | 4 | -33.72% / -33.79% |
| 2023–2026 | 10 bp | 113.83% | 98.90% | 100.98% | 99.71% | 14 | 16 | -16.65% / -18.75% |
| 2017–2026 | 30 bp | 161.22% | 172.72% | 83.86% | 284.32% | 0 | 12 | -34.52% / -33.79% |
| 2017–2022 | 30 bp | 31.94% | 37.23% | -3.62% | 85.49% | 0 | 6 | -34.52% / -33.79% |
| 2023–2026 | 30 bp | 107.80% | 82.88% | 81.53% | 98.91% | 14 | 17 | -16.98% / -18.75% |

Rejected. Only the later period passed. The December 16 archive shows SPY down 5.92% and HYG/LQD down 1.56% over 21 sessions with DBC leading. A post hoc check starting in 2017 took the first matching DBC signal and skipped overlapping holding periods. Between the next open and the 21st close, DBC beat SPY four times in eight comparisons. At 10 bp per side on both funds the median gap was +0.81 percentage points, ranging from -18.05 to +10.37. Four observations came from 2022. No change to paper orders.

### Public official purchase news

The public official monitor separates manually reviewed disclosures, news about purchases and reported endorsements. The study reads secondary headlines only. It does not download congressional disclosure records. The [House Clerk](https://disclosures-clerk.house.gov/FinancialDisclosure/ViewSearch) describes limits on use of those filings.

The collector substitutes a purchase search for a general statement poll after ten minutes, giving the earlier deadline priority and breaking ties in favor of endorsements. After two consecutive focused attempts the next poll is general. The fallback requests one day of headlines. The study registers its own baseline, excludes earlier publications, and accepts first versions received and recorded within six hours of publication. Explicit stock language and a ticker are required. Duplicate tickers are suppressed for seven days from the last accepted report, including across different officials. This can miss independent trades. The archive also shows excluded candidates.

Compare the next eligible open at least 15 minutes after registration to that session's close, charging 10 bp per side against gross SPY. This tests coverage timing. Ownership, amount, transaction date and ticker are unverified. A reported transaction may be old. No order is generated by this study.

The dashboard separately groups registered reports by the explicit “Buying Up To” dollar ceiling in the original headline. The exploratory split is below $100,000, at least $100,000, or unavailable. This threshold was chosen after reviewing sample headlines and before any forward scores. A ceiling of $100,000 does not establish a $100,000 purchase. Means weight each scored report equally. Pending reports remain in the registration count. The groups can share dates, and differences in publisher wording may influence the results.

### Scheduled news request spacing

Breaking World News and Market-Moving Statements share one scheduled slot per observer cycle. Scheduled polls are at least 60 seconds apart. Normally the oldest attempted feed goes first. When one feed fails immediately after the other succeeds, the failed feed gets one priority retry before rotation resumes. Host rate limits still apply. A longer cooldown can defer the actual network request. The ledger preserves that order across restarts. The first attempt takes priority for a feed with no history. A deferred poll leaves the latest health result untouched. Forced manual runs still check both sources. The targeted searches use their own existing timers within the statement feed's turns, so their realized intervals can be longer. Alpaca ticker news is collected separately.

This change addresses back-to-back requests to the same RSS host. It cannot recover missing headlines during local downtime. The December 16–17 local archive contained 106 fiscal.ai stories in six batches. Fifty arrived in the initial batch. Another 49 arrived in two batches after gaps of over seven hours between nearby statement-feed polls. Five of the 106 stories arrived within 15 minutes of their creation timestamps. Poll gaps describe observer activity and do not establish when the upstream vendor made a story available.

### Ticker news receipt audit

Use **Watchlist news → Check ticker news delays** or run `python -m finance_ai.news_latency` locally. The audit matches the first archived version of each numeric article ID to an exact successful ticker-feed timestamp in local worker logs. It groups only single-page receipts with matching new-story counts. Older logs without a page count used a single page. Missing or partial evidence stays separate. Poll intervals are measured from the previous logged success, including successes that returned no new stories. The audit does not infer an outage cause or change eligibility.

At the first check, 5 of 5 stories following gaps of at most 15 minutes were timely. All 51 stories after longer matched gaps were late, with creation timestamps inside the gaps. The 50 initial stories were unmatched. These figures describe just five matched batches. Vendor availability times, incomplete logs and watchlist changes limit interpretation.


**News search activity** on the public official monitor shows the latest completed attempt and latest success for each labeled search. The record count includes repeats and unrelated stories. A successful empty search is different from a failure. Older polls lack labels. Restoration uses completion times, including unsuccessful attempts. A missing search uses the oldest of the twelve saved attempts to estimate when its timer began.

### Rising dollar and monthly momentum

Run `python -m finance_ai.dollar_filter` for adjusted Alpaca SIP prices and the paper calendar. When 126-session momentum selects DBC, GLD, EEM or EFA and UUP closes above its close 21 sessions ago, substitute SPY. Otherwise retain the original selection. A separate control always substitutes SPY for those four funds. Monthly decisions use prior closes, next-open execution and 10 bp per fill including liquidation.

| Period ending no later than Dec 16, 2026 | Median cumulative filtered return | Median SPY | Wins vs SPY | Wins vs original | Wins vs unconditional substitution |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2017 onward | 276.23% | 255.45% | 12/21 | 19/21 | 20/21 |
| 2017 through 2023 | 94.24% | 134.99% | 3/21 | 16/21 | 13/21 |
| 2024 onward | 82.24% | 50.24% | 20/21 | 19/21 | 21/21 |

These staggered schedules overlap heavily. All periods have been inspected across many experiments. The early weakness against SPY argues against changing the armed trial. The unconditional control changes equity exposure and turnover, so the comparison cannot isolate currency timing.

Forward observation recorded before the December 17 open. UUP gained 3.18% over 21 sessions through December 16. The filter selects SPY while the original selects DBC. Compare SPY minus DBC from the December 17 adjusted open through the 21st trading session's adjusted close with 10 bp on each entry and exit. Keep this observation separate from broker fills. One outcome cannot validate the rule.

#### Does the dollar filter help specifically on DBC picks?

Run `python -m finance_ai.dollar_attribution` after the dollar filter replay. For each original pick, take its earliest eligible signal with entry in 2017 or later, skip the next 20 signal dates, then repeat before grouping by UUP direction. Use the next open through the 21st close with 10 bp per side for both funds. Only completed windows count.

| Original pick | SPY wins when UUP rose | Median SPY advantage (pp) | SPY wins otherwise | Median SPY advantage otherwise (pp) |
| --- | ---: | ---: | ---: | ---: |
| DBC | 11/16 | 3.16 | 3/14 | -2.11 |
| GLD | 7/14 | 1.09 | 8/18 | -0.50 |
| EFA | 0/2 | -0.82 | 2/5 | -0.48 |
| EEM | 5/6 | 3.32 | 8/14 | 0.39 |

Separately, group every eligible DBC entry by its offset on a 21-session schedule. Among rising-UUP entries, SPY averaged more than DBC on 17 of 21 schedules. The median of those schedule means was +1.16 percentage points. Excluding 2026 entries reduced that to 9 of 21 and -0.33 points. SPY still did relatively better against DBC in rising than in other dollar periods on 16 of 21 schedules excluding 2026. Relative improvement alone does not justify switching. The schedules overlap, the samples are small and the comparison was motivated by the current pick. Retain the forward observation without changing paper orders.

### Checking the forward comparisons against historical data

Run `python -m finance_ai.forward_check` with Alpaca data access. This uses a temporary directory for simulated registration and archive replay. It exercises first-session and final-session scoring on completed history through December 16, 2026. It checks SPY and DBC over 21 sessions starting November 17 and SPY, RSP and QQQ over 63 sessions starting September 18. Both passed using adjusted SIP bars. The checker independently computes returns from single-symbol calls and checks the batch results, including SPY minus DBC and both equal-dollar allocations. Both endpoints use the same vendor. This cannot verify when daily bars first become available or whether the vendor subsequently revises them. These checks contribute no prospective observations.

#### Does UUP help time a fixed number of substitutions?

Run `python -m finance_ai.dollar_matched` after building the dollar filter panel. Within each rebalance schedule, original fund and entry year, hold the number of switches to SPY fixed. If the rule switched k times in n eligible windows, uniform random selection would include each window with probability k/n. Multiply that probability by the sum of the 21-session SPY-minus-fund return gaps to obtain the exact expected sum. Subtract this from the observed sum and divide by the total switch count, including forced switches. Each window uses the next adjusted open and 21st adjusted close with 10 bp per side. Periods begin in 2017 and exclude windows ending after the cutoff.

| Original picks | Last exit allowed | Schedules ahead of random average | Median advantage per switch (percentage points) |
| --- | --- | ---: | ---: |
| All four | Dec 16, 2026 | 20/21 | 0.98 |
| All four | Dec 31, 2025 | 16/21 | 0.75 |
| All four | Dec 31, 2023 | 16/21 | 0.79 |
| DBC | Dec 16, 2026 | 18/21 | 1.52 |
| DBC | Dec 31, 2025 | 17/21 | 1.17 |
| DBC | Dec 31, 2023 | 17/21 | 1.17 |

The full DBC sample has a median of 16 switches per schedule, including 14 in groups with a choice of dates. The comparison uses realized annual counts known only in hindsight. It measures timing relative to random substitution, with no claim that switching beats holding DBC or that the portfolio beats SPY. It excludes portfolio turnover effects between windows. Schedules overlap and historical experiments share data. Retain the registered forward test.

#### Dollar timing versus relative strength

Run `python -m finance_ai.dollar_relative` after the dollar filter replay. Compare switching when UUP rose with switching when SPY outperformed the selected fund over the same 21 completed sessions. Score disagreements using the next open through the 21st close with 10 bp per side. For each staggered schedule, average the dollar rule's advantage over the price rule on disagreements.

| Picks | Last completed window | Positive schedules | Median of mean gaps (pp) |
| --- | --- | ---: | ---: |
| All four | Dec 16, 2026 | 12/21 | +0.074 |
| All four | Dec 31, 2025 | 7/21 | -0.476 |
| DBC | Dec 16, 2026 | 13/21 | +0.399 |
| DBC | Dec 31, 2025 | 8/21 | -0.171 |

The dollar rule beat random timing on 16 of 21 DBC schedules even after matching by year, fund, signs of both monthly returns and which fund led. Only six switches per schedule at the median had alternative dates in those groups. A favorable comparison with random dates does not establish superiority over the simple price rule. Schedules overlap.

On December 16 both funds had declined, DBC led SPY and UUP rose. Among DBC selections since 2017, taking the first such signal and skipping the next 20 sessions left four completed matches. SPY minus DBC was -13.087, +11.855, -7.748 and +2.334 percentage points for signals on April 22, June 23 and September 13 of 2022 and November 6 of 2026 respectively. This small, clustered sample provides little basis to override the paper trial.

### Where did the 126-session momentum come from?

Run `python -m finance_ai.session_components` after building the dollar filter panel. Compound each adjusted open divided by the preceding close for overnight momentum, and each close divided by its open for regular-session momentum. Use only completed days. Each ranking selects its highest positive return or holds cash. Both portfolios hold the actual fund across full days between rebalances. Neither tries to capture only one part of a day. The replay uses the next open, 21-session rebalancing, 10 bp per side and final liquidation.

| Period | Overnight rank | Regular rank | Original | SPY | Overnight wins vs SPY | Regular wins vs SPY |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2017 through Dec 16, 2026 | 152.47% | 135.10% | 148.77% | 255.45% | 0/21 | 2/21 |
| 2017 through 2023 | 48.36% | 129.02% | 61.67% | 134.99% | 0/21 | 9/21 |
| 2024 through Dec 16, 2026 | 79.76% | 4.19% | 55.71% | 50.24% | 21/21 | 0/21 |

Returns are median cumulative simulations over overlapping schedules. On December 16 the overnight ranking selected SPY and the regular ranking selected DBC. DBC gained 4.994% during regular sessions and lost 1.663% overnight, compounding to 3.248%. The sharp historical reversal and repeated use of these periods make the recent result insufficient to replace the paper strategy.

#### Dependence on gold

Run `python -m finance_ai.overnight_stress` on the same adjusted panel. Across the 21 schedules starting in 2024, GLD supplied the largest single continuous holding gain relative to SPY every time. Consecutive identical picks count as one position. The prior position earns the move through the next rebalance open. The last position exits at the final close.

Replacing the best positive holding with SPY reduced wins from 21 to 12 schedules. Replacing the best two reduced wins to eight. This hindsight diagnostic ranks by gross log return relative to SPY and recalculates 10 bp costs after merging adjacent identical positions. The original log wealth ratios reconcile with the simulator on every schedule.

Separately, excluding GLD from the eligible universe and reranking at every decision yielded zero wins against SPY across all 21 starts in 2024 and all 21 starts in 2017 through December 16, 2026. This sensitivity test was chosen after seeing the attribution. The overlapping schedules share market history. The recent result depends heavily on gold exposure and provides weak support for using the overnight ranking alone.

### RSS selection when a response exceeds 75 items

The fallback now favors items aged zero to 15 minutes at receipt, then items up to six hours old, then remaining records including missing or future timestamps. Publisher ordering is preserved within tiers. Responses of 75 or fewer stay unchanged. This uses the same requests and per-response limit.

Replay of 70 world-news and 74 statement RSS payloads in the local raw archive from December 17, 2026, 02:00 to 06:07:33 UTC counted distinct external IDs within each feed. Within 15 minutes of publication the world-news count rose from 7 to 12 and statements remained at 14. Within six hours the counts rose from 42 to 62 and 121 to 131 respectively. No previously selected IDs in either window were lost in this sample. Older items can be displaced. The replay measures coverage in saved responses, with no historical insertion into forward studies and no inference about profitability.

### Auditing forward news timing

Run `python -m finance_ai.headline_timing_audit` after session assignment. It reads the local study database and requests the Alpaca calendar. It checks publication, observation and registration order, the earliest open with at least 15 minutes of lead time, scheduled close, duplicate exclusion and any stored score against its recorded bars and 16-minute delay. An unassigned call fails the audit until scheduling finishes. The check cannot independently verify the publisher timestamp or archived prices.

Before the December 17 open, WMT, V, AMZN and CVX were comparison observations. FRVO was the separate conditional financing pilot. All five were unscored and the second CVX article was excluded. These research observations do not place orders.

### Gold exposure versus gold timing

Run `python -m finance_ai.gold_exposure` after building the dollar filter panel. For each overnight ranking replay, find the initial GLD allocation in a buy-and-hold GLD/SPY portfolio that matches the fraction of sessions invested in GLD. Match the average portfolio weight at daily opens after price drift. The control requires hindsight. A second diagnostic keeps the actual GLD holding intervals and uses SPY everywhere else. Each simulation includes 10 bp per side and liquidation.

| Period | Median time in GLD | Matched passive | Overnight rank | GLD timing with SPY | Overnight wins vs matched |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2017 through Dec 16, 2026 | 20.23% | 240.49% | 152.47% | 265.98% | 1/21 |
| 2017 through 2023 | 12.35% | 125.10% | 48.36% | 91.71% | 0/21 |
| 2024 through Dec 16, 2026 | 39.84% | 59.49% | 79.76% | 85.73% | 19/21 |

Returns are median cumulative simulations on overlapping schedules. The GLD timing diagnostic beat the matched control on 21 of 21 recent starts and only one of 21 earlier starts. Average gold exposure alone does not explain the recent results. The change across periods and retrospective choice of gold make the evidence insufficient to change the trial.

### NASA named recipient study

The first run sets a new baseline in the news ledger. Only first versions from the existing NASA contracts feed qualify. Require publication after baseline, a modification timestamp between publication and receipt, and recording within six hours of publication. The five-name mapping covers Northrop Grumman Systems Corporation, Rocket Lab, Lockheed Martin Corporation, The Boeing Company and Viasat. Match explicit contract or selection wording, including a narrow Rocket Lab joint vendor phrase. Reject multiple recognized matches. A match is an issuer proxy for review and does not establish contract size, sole ownership or guaranteed revenue.

The study uses the first eligible opening at least 15 minutes after recording. Compare the stock through that close after 10 bp on each side with gross SPY. A duplicate issuer on the same session contributes once. No orders are generated. The six historical releases used to inspect wording are excluded. The NASA search covers ten recent releases matching contract, and the archive limits text to 6,000 characters. Missing releases and recipient aliases can reduce coverage.

### NASA recipient coverage replay

Run `python -m finance_ai.nasa_replay` with Alpaca access. The first run caches three pages from NASA's contract search. A new cache made later can include different releases. The December 17 snapshot included 300 distinct results going back to November 2021. Only two matched the forward wording, the previously reviewed Rocket Lab and Northrop Grumman cases. An exploratory variant for company names followed by city and state found four additional candidates. Three had latest modification timestamps more than six hours after publication. The remaining [Rocket Lab announcement](https://www.nasa.gov/news-release/nasa-awards-launch-service-task-order-for-asperas-galaxy-mission/) had a simulated May 15, 2025 open-to-close gap of +5.86 percentage points versus gross SPY after 10 bp per side on the stock.

The replay assumes immediate access to the latest revision at its modification time and waits at least 15 minutes before an eligible open. Historical receipt times are unknown. The wording was chosen after inspecting these releases. There is just one additional eligible case and no change to the registered rule or paper orders.

### NASA results in the context of ordinary stock moves

After the coverage replay, run `python -m finance_ai.nasa_controls`. The comparison uses the prior 252 sessions for each stock. It also selects the 20 closest prior sessions by absolute difference in the stock's opening gap relative to SPY. Both gaps use the preceding adjusted close. The ranking ignores closing outcomes. The opening price is available only at the open, so this is a retrospective comparison.

| Stock and session | Open-to-close excess after stock costs | Prior days at least as high | Similar openings at least as high |
| --- | ---: | ---: | ---: |
| RKLB May 15, 2025 | +5.86 pp | 28/252 | 3/20 |
| NOC Nov 24, 2026 | +0.21 pp | 90/252 | 7/20 |
| RKLB Dec 9, 2026 | +0.35 pp | 111/252 | 9/20 |

All three returns reconciled with the original replay. The largest result came from the exploratory wording variant. Other news could have contributed. A separate RKLB ticker query from May 14, 2025 at 00:00 UTC through May 15 at 20:00 UTC returned zero stories, leaving competing catalysts unresolved. These counts are descriptive and do not establish causality or forecast accuracy.

### Does volume improve direction confirmation?

Run `python -m finance_ai.volume_confirmation` after building the dollar filter panel. For the positive 126-session momentum pick, sum the last 21 sessions of share volume signed by close-to-close price direction. Flat days contribute zero. Switch to SPY if the sum is negative and preserve cash when no asset qualifies. Compare with equal weight per session. Both replays use the prior close, next open, 21-session rotation and 10 bp per fill including liquidation.

| Period | Volume rule | Day count | SPY | Volume wins vs day count | Volume wins vs SPY |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2017 through Dec 16, 2026 | 185.36% | 202.96% | 255.45% | 9/21 | 1/21 |
| 2017 through 2023 | 75.33% | 94.72% | 134.99% | 8/21 | 0/21 |
| 2024 through Dec 16, 2026 | 53.95% | 66.45% | 50.24% | 8/21 | 13/21 |

These are median cumulative historical returns across overlapping schedules. On December 16, DBC had five more down days than up days. Down-day volume exceeded up-day volume by 20.98% of total volume. This measure cannot identify who was selling. Both rules would select SPY. Neither beat SPY consistently across the full sample. Retain the original trial.

## Do three warnings add independent evidence?

Run `python -m finance_ai.signal_overlap` with the dollar study cache. When momentum selects DBC, GLD, EFA or EEM, switch to SPY if at least two conditions hold over 21 sessions. UUP rose, declines outnumbered advances, or volume on declining days exceeded volume on advancing days. Unchanged closes count toward neither side.

Of 1,337 eligible signals, 304 had at least one of the two price and volume warnings and 152 had both. Treating them as independent votes risks double counting. For DBC, SPY won only 4 of 8 nonoverlapping unanimous cases and 9 of 13 majority cases. Each rule takes its first qualifying signal and skips the next 20 sessions. These event comparisons use next open to session 21 close.

The portfolio replay includes unchanged positions, next-open rotations every 21 sessions and 10 basis points per side including liquidation. Figures are median cumulative net returns across 21 staggered starts.

| Period | Majority | Original momentum | SPY | Majority wins vs SPY |
| --- | ---: | ---: | ---: | ---: |
| 2017 through Dec 16, 2026 | 174.42% | 148.77% | 255.45% | 0/21 |
| 2017 through 2023 | 78.46% | 61.67% | 134.99% | 0/21 |
| 2024 through Dec 16, 2026 | 64.29% | 55.71% | 50.24% | 13/21 |

The recent median worst drawdown was 23.97% versus 18.75% for SPY. The schedules share most trading days and the rule was selected after inspecting the events. These are exploratory results. Keep the paper trial unchanged.

### Does the dollar resolve split decisions?

Run `python -m finance_ai.dollar_vote` to hold the two price and volume votes fixed and replace the UUP vote with a constant. Only disagreements between those two votes can change the trade. Each cell shows wins / ties / losses for using UUP and the median paired difference in cumulative net return, in percentage points.

| Period | Against keeping the pick on splits | Against switching to SPY on splits |
| --- | ---: | ---: |
| 2017 through Dec 16, 2026 | 16 / 0 / 5 (+19.54) | 7 / 1 / 13 (-6.79) |
| 2017 through 2023 | 11 / 1 / 9 (+4.36) | 5 / 6 / 10 (0.00) |
| 2024 through Dec 16, 2026 | 17 / 1 / 3 (+8.31) | 8 / 3 / 10 (0.00) |

Switching on every split beat buy-and-hold SPY on 14 recent schedules but zero full-period schedules. The dollar vote has no demonstrated advantage over this simpler fallback. This comparison only evaluates UUP as a tie breaker. It leaves the separately registered dollar experiment intact.

### Multi-company coverage of Trump trading

Run `python -m finance_ai.official_review` manually to save a timestamped 30-day Google News RSS snapshot in `research_runs/official-review/`. The December 17 scan retained 22 of 47 stories. Two headlines named Trump as buyer, one described his investment team and 19 discussed trading more generally. The latest retained publication was December 14. None qualified as fresh within six hours.

Review the linked sources before drawing conclusions. Company mentions come from a small fixed vocabulary and may refer to sales, comparisons or unrelated context. Multiple stories can cover one disclosure. Publication dates and observation times do not establish transaction dates. This separate tool cannot submit orders or backfill the prospective study.

For ongoing monitoring, run one instance of `python -m finance_ai.official_watch` from the checkout root. It imports matching hash-verified snapshots and polls every 15 minutes while the process runs. The local dashboard shows the latest successful poll and up to 100 original headlines under **Public official trade monitor → Trump trading coverage**. Repeated URLs retain their earliest observed text and time. Different URLs may describe one event. The collector has no automatic startup after reboot and runs independently of the paper worker.

### Missed entry windows, December 15 to 17, 2026

Run `python -m finance_ai.entry_coverage 2026-12-15 2026-12-16 2026-12-17` against the local collector and `python -m finance_ai.opening_quotes --through 2026-12-17` for a separate five-session IEX replay. Same-day replays require 16 minutes after the entry window ends.

| Date | Local poll starts | Both quotes valid / 600 | Valid again after 5 seconds | SPY above 10 bp | DBC above 10 bp |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dec 15 | 0 | 600 | 595 | 4 | 0 |
| Dec 16 | 0 | 592 | 587 | 8 | 0 |
| Dec 17 | 0 | 600 | 595 | 14 | 0 |

The replay checks quote age and spread at one-second intervals. Cost compares the ask five seconds later to the starting midpoint where both symbols passed at both times. Samples overlap. Historical availability cannot establish real-time delivery, order eligibility, fills or investment returns. No orders or scores were backfilled.

### First-hour timing sensitivity

Run `python -m finance_ai.first_hour` with the original dollar registration. This exploratory check uses adjusted SIP minute opens on December 17. DBC lacked a 10:29 ET bar, so the shared exit uses the first trade in the 10:30 ET minute. Each leg pays 10 basis points per side.

| Entry ET | SPY net | DBC net | SPY minus DBC |
| --- | ---: | ---: | ---: |
| 09:30 | +0.790% | -0.131% | +0.921 pp |
| 09:35 | +0.532% | -0.183% | +0.714 pp |

These overlapping windows describe one morning. Minute opens may occur at different seconds and do not prove executable prices. The hypothetical comparison cannot replace broker fills or the registered 21-session outcome.

### Can delayed import reports inform the next session?

The local BLS feed first recorded the November reading of +0.8% at 11:26 ET on December 17, after the first-hour comparison. Run `python -m finance_ai.import_delay` against the archived direction study to evaluate a next-session open entry. Hold through the first or fifth session close. DBC pays 10 basis points per side against a frictionless SPY benchmark. Values are average excess returns in percentage points.

| Release dates | Monthly change | Reports | One session | Five sessions |
| --- | --- | ---: | ---: | ---: |
| 2016 to 2022 | Higher | 51 | -0.160 | -0.233 |
| 2016 to 2022 | Lower | 26 | -0.439 | -0.520 |
| 2023 to October 2026 | Higher | 26 | +0.094 | +0.200 |
| 2023 to October 2026 | Lower | 12 | +0.236 | +0.177 |

In the recent sample, higher readings trailed lower readings over one session and led by only 0.023 points over five. Both groups lost to SPY in the earlier period. These are historical release dates with possible archive corrections and no proof of local receipt at the time. The direction alone does not justify a new paper rule.

### Opening reaction to the FRVO conditional loan report

Run `python -m finance_ai.headline_hour 2026-12-17` on the local headline archive. The pilot record preceded the open by almost ten hours. The opening-hour test was chosen after registration and remains exploratory. It uses adjusted SIP minute opens, charges the stock 10 basis points per side and compares against frictionless SPY. Missing exact minutes stay unscored.

| Entry to exit (ET) | FRVO minus SPY | Prior 20 sessions at least as high |
| --- | ---: | ---: |
| 09:30 to 10:30 | +4.933 pp | 4 |
| 09:35 to 10:30 | +3.938 pp | 2 |

Both rows describe one event. The historical comparisons include all prior 20 sessions regardless of other news. FRVO regularly made large moves in this sample. The figures cannot establish causation or trade execution. AMZN, CVX, V and WMT were comparison records only. The registered close-based score is computed separately.

### Could the FRVO reaction pass quote checks?

Run `python -m finance_ai.frvo_quotes` for the December 17 pilot. From 09:35 through 09:44:59 ET, FRVO passed the IEX age and spread checks at only one of 600 one-second samples. The spread failed 550 times and 49 samples were invalid or stale. SPY passed all 600. No pair passed twice five seconds apart. FRVO also failed at 10:30.

The separate historical SIP check uses a 15-second maximum age, five-second maximum cross-symbol timestamp difference and 15 basis point spread limit. FRVO displayed 92.38 basis points at 09:35 and 16.51 at 10:30. SPY displayed 0.14 at both boundaries. Both FRVO boundaries failed, so the quote-based return is unavailable. The diagnostic keeps displayed widths separate from eligible prices. The earlier minute-bar return remains a research observation only. FRVO is outside the paper portfolio.

### Headline liquidity replay

Run `python -m finance_ai.headline_quotes 2026-12-17` for an assigned session after 10:46 ET. The dashboard shows the last 20 archived sessions. Each symbol and SPY must have fresh historical SIP quotes within five seconds of one another at 09:35, 09:35:05 and 10:30 ET. Both legs use the recheck ask and exit bid without extra fees. Failed checks leave returns blank. A pass cannot guarantee real-time IEX availability or execution.

On December 17 the four comparison stocks passed. The DOE pilot failed all three spread checks. No qualifying pilot return was established. The manual replay is separate from the scheduled close-based evaluation.

Run one local instance of `python -m finance_ai.headline_quote_watch` from the checkout root for automated replay. It checks assigned sessions every 15 minutes while running, starting at 10:46 ET for normal sessions. The replay also checks the broker calendar and actual opening time. Each cycle catches up at most two successful archives, newest first. Only previously recorded assignments are eligible. Missing stories and missed orders cannot be recovered this way.

The process prints waiting, verified, pending and conflicting session dates. Verification compares the archive digest, day, assignments and ticker set. Conflicts need inspection and remain untouched. Network failures are retried on later cycles. This local process does not wake the computer or restart after reboot.

## SPY unless one asset leads across three horizons

Run `python -m finance_ai.unanimous_leader` on the dollar study's adjusted price cache. Every 21 sessions, rank the eight paper funds by trailing 21, 63 and 126 session returns. Only switch away from SPY when the same alternative is uniquely first and positive over all three periods. Use next-open fills and 10 basis points per side including liquidation.

| Period ending Dec 16, 2026 | Model median net | Original median net | SPY median net | Model beats SPY | Model median worst drawdown |
| --- | ---: | ---: | ---: | ---: | ---: |
| From 2017 | 218.19% | 148.77% | 255.45% | 7/21 | 33.79% |
| From 2024 | 53.14% | 55.71% | 50.24% | 11/21 | 17.66% |

Across 2017 through 2023 alone the model beat SPY only 4 times in 21 schedules. The full-period median drawdown matched SPY. In the recent period the model's cumulative net returns ranged from -3.71% to +83.78%, while SPY ranged from +46.27% to +53.48%. The schedules overlap and changing the initial date changes subsequent rebalances. The December 16 research selection was SPY. The large timing dependence and full-period shortfall argue against promotion.

### Spreading entries across 21 sessions

Run `python -m finance_ai.leadership_ramp`. Divide initial capital equally across 21 schedules, starting one each trading day. Each schedule trades every 21 sessions using the previous close and next open. Uninvested cash earns zero. SPY follows the same purchase schedule. Both pay 10 basis points per side including final liquidation. Exact fractional shares are assumed.

| Period | Median model net | Median SPY net | Median paired gap | Gap without costs | Median drawdown, model / SPY |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2017 through Dec 16, 2026 | 214.47% | 251.91% | -37.51 pp | -8.10 pp | 30.35% / 33.79% |
| 2017 through 2023 | 110.92% | 132.65% | -21.75 pp | -8.84 pp | 30.35% / 33.79% |
| 2024 through Dec 16, 2026 | 44.87% | 46.78% | -1.98 pp | +2.21 pp | 13.46% / 18.75% |

The 21 overlapping launch dates produced recent net returns of 42.75% to 47.89%. The narrower range comes with highly similar portfolios. The strategy lost to matched SPY after costs on every launch date across all periods. Removing costs reversed every recent comparison but none of the full-period comparisons. For the earliest launch in each period both final returns matched the arithmetic means of the separate 21 schedules in the preceding study.

### Keep established leaders until they lag SPY

Run `python -m finance_ai.leader_retention`. Each of the 21 schedules keeps its existing non-SPY holding at its scheduled rebalance if its trailing 126-session return equals or exceeds SPY, even when both declined. Otherwise the three-horizon entry rule applies. Same next-open execution and 10 basis points per side as above.

| Launch period | Median net | Matched SPY | Median worst drawdown | SPY drawdown | Median trade legs |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2017 through Dec 16, 2026 | 311.62% | 251.91% | 28.57% | 33.79% | 920 |
| 2017 through 2023 | 187.53% | 132.65% | 28.57% | 33.79% | 570 |
| 2024 through Dec 16, 2026 | 38.62% | 46.78% | 27.27% | 18.75% | 394 |

Carrying the portfolios launched in 2017 through the year boundary also produced a recent shortfall. From the last close of 2023 through Dec 16, 2026, median returns were 43.02% versus 51.11% for SPY. Median worst drawdown reached 27.46% versus 18.75%. All 21 recent comparisons lost under both treatments. These overlapping launches share much of their price history. This exploratory result does not support adopting the rule for the current trial.

### Where the retained portfolio gained and lost

Run `python -m finance_ai.retention_attribution`. Each holding interval measures the change in how many SPY shares the position could buy. Convert that change to terminal wealth using the final SPY price after liquidation. Account for intermediate switching costs separately. The components reconcile to each simulated portfolio's net gap against matched SPY across all 63 launch and period combinations.

| Mean contribution in percentage points | 2017 to 2023 | 2024 to Dec 16, 2026 | Full period |
| --- | ---: | ---: | ---: |
| QQQ | +54.39 | -5.98 | +67.06 |
| DBC | +30.39 | -4.25 | +33.00 |
| GLD | -11.82 | +4.76 | -4.98 |
| EEM | +0.76 | -0.31 | +0.11 |
| TLT | -12.71 | 0.00 | -19.23 |
| Switch costs | -6.19 | -2.37 | -16.31 |
| Total before rounding components | +54.82 | -8.15 | +59.66 |

These are means across overlapping starts. Each period starts with fresh cash, so columns do not add across time. In the recent period the initial DBC intervals contributed -5.59 points and subsequent holds added 1.34. QQQ lost on both initial intervals (-2.45) and subsequent holds (-3.52). GLD added 8.18 on entry intervals and lost 3.42 on subsequent holds. Removing a fund would change later allocations, so these figures cannot predict the outcome of dropping a fund.

### Direct tests of entry and exit timing

Run `python -m finance_ai.retention_timing`. Delay each new DBC purchase five trading sessions, park the capital in SPY and keep the original rebalance dates. Separately, require QQQ to match or beat SPY over 63 sessions as well as 126 to retain it. Apply both rules together as a third comparison. All variants use prior closes, next-open transactions, 21 schedules and 10 basis points per side.

| Median paired change versus retention, percentage points | 2017 to 2023 | 2024 to Dec 16, 2026 | Full period |
| --- | ---: | ---: | ---: |
| DBC delay | -6.81 | +0.48 | -8.70 |
| QQQ exit check | -42.90 | -3.28 | -69.21 |
| Both | -51.67 | -2.72 | -79.81 |

None beat matched SPY on any of the 21 overlapping recent launches. The earlier attribution identified losing positions but did not establish a timing error. The five-session delay helped slightly in the recent period and hurt over the full sample. The faster QQQ exit hurt in both periods. These variants were chosen after inspecting attribution and remain exploratory.

### Does the retention result survive ETF substitutions?

Run `python -m finance_ai.retention_proxies` after preparing the dollar study cache. The script checks all 2,755 sessions and confirms that the fresh adjusted SPY opens and closes match the original panel. It holds the rule, 21 staggered allocations and 10 basis point costs fixed. The full alternative set replaces QQQ, EFA, EEM, IEF, TLT, GLD and DBC with VUG, VEA, VWO, VGIT, VGLT, IAU and GSG respectively.

| Median net return gap to matched SPY, percentage points | 2017 to 2023 | 2024 to Dec 16, 2026 | Full period |
| --- | ---: | ---: | ---: |
| Original | +54.88 | -8.21 | +59.70 |
| VUG for QQQ | -31.60 | -17.83 | -75.98 |
| GSG for DBC | +49.25 | -9.55 | +48.43 |
| All seven substitutions | -40.17 | -18.19 | -88.11 |

QQQ and VUG had a daily return correlation of 0.9802 on the full input panel. Both rose or both failed to rise on 92.45% of days. Substituting VUG still reversed all 21 full-period comparisons. Fund differences can change relative rankings, subsequent holdings and realized returns. These funds have distinct exposures and share the same historical period. This sensitivity test limits confidence in generalizing the original result.

### Separate the growth signal from the fund held

Run `python -m finance_ai.growth_cross` after the ETF substitution study. One fund supplies growth prices for all rankings and retention decisions. A second fund supplies execution prices and valuations whenever the growth allocation is selected. Other funds, schedules and costs stay fixed. Both original pairings reproduced the prior results for all 63 period and launch combinations.

| Signal / holding | 2017 to 2023 | 2024 to Dec 16, 2026 | Full period |
| --- | ---: | ---: | ---: |
| QQQ / QQQ | +54.82 | -8.15 | +59.66 |
| QQQ / VUG | +27.48 | -4.87 | +34.03 |
| VUG / QQQ | -19.71 | -20.39 | -67.97 |
| VUG / VUG | -31.49 | -17.90 | -75.87 |

Cells are mean cumulative net percentage points versus matched SPY across 21 overlapping starts. Switching the signal changed 21.58% of full-period allocation decisions, counting both growth funds as one category. Averaging the two substitution orders attributes -118.76 points to the signal and -16.76 to the holding. This accounting splits their interaction equally. Every recent pairing lagged SPY on average, so the result does not justify changing the trial.

### Archived noon checks

Run `python -m finance_ai.noon_checks` after 12:16 ET to reproduce stored cross-market forecasts from their saved daily bars and archive the opening comparison. The dashboard shows the latest 20 completed replays. The local archive can detect accidental changes through checksums but cannot independently certify observation times.

| Session | Momentum | Cross-market | Benchmark |
| --- | ---: | ---: | ---: |
| Dec 16, 2026 | DBC -0.315% | IEF -0.087% | SPY +0.090% |
| Dec 17, 2026 | DBC +0.311% | IEF -0.142% | SPY +1.314% |

These partial-session SIP ask-to-bid returns omit fees and additional slippage. The stocks and funds were never purchased by this replay. No changes to longer-horizon scores or paper orders follow from these observations.

### Afternoon sector breadth comparison

The December 17, 2026 call selected QQQ at 12:19:47 ET. Two of eleven sectors outpaced SPY. Registration SHA-256 is `882d199de6ad865edbbbc8bb8b2518b77fcada39891e26002ee7dca7567555f0`.

Run `python -m finance_ai.afternoon_breadth --watch` from the checkout root. Every five minutes the local process checks for an eligible session and unscored registrations. It can recover delayed evaluations after sleep. Forecasts require the PC awake between 12:17 and 12:45 ET on a full session. No historical registrations are created.

Compare adjusted SIP minute opens at 09:35 and 12:00 ET. If six or more of XLB, XLC, XLE, XLF, XLI, XLK, XLP, XLRE, XLU, XLV and XLY strictly beat SPY, select RSP. Otherwise select QQQ. Keep both fixed alternatives and SPY for comparison. Score from 13:00 asks to 15:50 bids after 16:06 ET. Quotes require age at most 15 seconds, spread at most 15 basis points and timestamp skew at most five seconds. A failed quote check leaves the session unscored. This hypothetical study excludes fees and further slippage. It cannot place orders. The rule was designed after seeing the first morning's market performance.

### Historical check of afternoon breadth

Run `python -m finance_ai.afternoon_history` followed by `python -m finance_ai.afternoon_timing`. These use separate files from the forward archive. All 20 full sessions from November 17 through December 16, 2026 passed the minute and SIP quote checks. The model picked QQQ seven times and RSP thirteen times.

| Fixed alternative | Wins | Ties | Losses | Mean gap per afternoon (bp) |
| --- | ---: | ---: | ---: | ---: |
| SPY | 9 | 0 | 11 | -4.738 |
| RSP | 4 | 13 | 3 | +0.325 |
| QQQ | 7 | 7 | 6 | -6.437 |

Of 77,520 ways to assign seven QQQ days and thirteen RSP days, 51,988 matched or exceeded the model's arithmetic mean. Its timing cost 2.042 basis points per afternoon relative to the mean of those assignments. This descriptive comparison ignores serial dependence. It uses displayed spreads, excludes additional fees and slippage, and does not measure an overnight strategy. No historical result is included in the forward scorecard.

### Afternoon spread and outlier audit

Run `python -m finance_ai.afternoon_costs` on the separate historical archive. Predictions are recomputed from the two morning observations. The audit checks boundary quotes and reconstructs returns before summarizing the 20 full sessions.

The mean gap against SPY was -4.552 basis points using quote midpoints and -4.738 crossing displayed spreads. The chosen fund lost 0.651 basis points to spreads on average and SPY lost 0.465. The difference explains about 4% of the observed deficit. Neither calculation includes extra fees, slippage or execution delays.

Leaving out any one session produced mean gaps from -6.452 to -2.849 basis points after spreads. The worst day was December 16. It took removing the three worst days together to reach a nonnegative mean. That hindsight check is descriptive only. All observations remain in the results. The seven QQQ selections averaged -4.286 basis points versus SPY and the thirteen RSP selections averaged -4.980. These small samples do not establish future performance.

### Forward test of attention around reported Trump trades

Starting December 17, 2026 at 18:00 UTC, run `python -m finance_ai.official_attention --watch` alongside the official news watcher. This local process checks the latest 100 archived links every five minutes while awake. The 23 reports already collected arrived more than six hours after publication and are excluded.

A prediction requires a publication after the study begins, registration within six hours of publication, and exactly one recognized company in the headline vocabulary with a supported ticker. Other unrecognized companies may still appear. Suppress a second registration for that ticker for seven days. Use the first regular opening at least 15 minutes after registration.

The hypothesis is that the absolute difference between the stock and SPY open-to-close percentage returns exceeds the median absolute difference over the preceding 20 trading sessions. Score after the close plus 16 minutes using adjusted SIP bars. This measures unusual movement in either direction. It cannot verify ownership, attribute causality, establish profitability or place orders. The dashboard shows current intake eligibility separately from completed and pending predictions.

### Local collector activity

The paper dashboard reads recent local log entries for the four standalone research processes. A warning appears when a log is missing, the last poll failed, a quote archive conflicts, or the expected polling interval plus two minutes has elapsed. A recent log cannot establish uninterrupted coverage.

On Windows inspect the four processes with `./scripts/start-research-watchers.ps1 -PythonExecutable (Get-Command python.exe).Source -InspectOnly` using the project environment. Omit `-InspectOnly` to launch missing research processes and save copies of prior logs. Detection matches Python module names across local checkouts. This helper leaves the paper service, power settings and automatic startup unchanged.

The first registered December 17 afternoon observation selected QQQ. The delayed SIP ask-to-bid replay returned +0.0873% for QQQ, +0.0879% for SPY and -0.0330% for RSP. The local watcher scored after a collection gap. This was one hypothetical session with no broker fills.

### A positive week with every tracked sector below trend

Run `python -m finance_ai.weekly_breadth`. The December 17 close showed SPY up 2.22% in five sessions while zero of the nine tracked sector funds closed above their 50-session average. The archived cross-market forecast selected IEF and the original momentum rule selected DBC.

Using the 2016 through October 2026 breadth panel, first select the earliest weak close and skip the following 20 sessions after each selection. Only two of the 18 starts had positive five-session SPY returns, March 27, 2020 and November 1, 2023. Both DBC and IEF lagged SPY in both episodes.

As a sensitivity check, require both conditions before spacing the windows. That leaves five nonoverlapping periods from 21 qualifying closes. DBC beat SPY twice with a median gap of -0.901 percentage points. IEF never beat SPY and its median gap was -6.261 points. All returns use the next open through the 21st close with 10 basis points per side. The two samples overlap and neither reaches the existing 20-episode threshold. No change to the trial.

### Near-close headline replay

Run `python -m finance_ai.headline_close 2026-12-17` after the headline liquidity archive exists and at least 16 minutes after market close. The dashboard pairs each local daily-bar result with the same registered article, symbol and session. The replay requires both opening checks and a new quote five seconds before the scheduled close. A failed 10:30 exit alone does not invalidate this different horizon.

| December 17 symbol | Daily excess (pp) | Quote excess (pp) |
| --- | ---: | ---: |
| FRVO pilot | +3.439 | Entry spread rejected |
| AMZN comparison | -0.405 | +0.297 |
| CVX comparison | -1.539 | -1.043 |
| V comparison | -0.794 | -0.554 |
| WMT comparison | -0.675 | -0.501 |

Daily returns use the stock open and close with 10 basis points per side against gross SPY. The manual quote replay crosses displayed SIP spreads for both legs at 09:35:05 and 15:59:55 ET with no additional fees. Timing and cost assumptions both differ. These are retrospective estimates without broker fills.

### Afternoon breadth replay over 63 full sessions

Run `python -m finance_ai.afternoon_history --sessions 63` with Alpaca historical access, then `python -m finance_ai.afternoon_timing`. These sessions end before the first prospective call. The rule uses 09:35 to noon sector returns and buys RSP if at least six sectors beat SPY, otherwise QQQ. Each fund enters at the 13:00 Eastern ask and exits at the 15:50 bid. These quotes approximate fills. SPY covers the same hours only.

| 2026 dates | Sessions | Mean return (bp) | Mean excess over SPY (bp) | Wins vs SPY |
|---|---:|---:|---:|---:|
| Sep 17 to Nov 16 | 43 | 2.653 | 5.027 | 22 |
| Nov 17 to Dec 16 | 20 | -12.748 | -4.738 | 9 |
| Combined | 63 | -2.236 | 1.927 | 31 |

All sessions had usable quotes. Adding an illustrative two basis points of round-trip friction reduces the rule's mean to -4.236 bp. Across 63 circular shifts of the choices, including the original, 17 matched or beat the observed mean. This descriptive check preserves 27 QQQ and 36 RSP choices and does not establish statistical significance. The recent reversal and negative absolute return leave this rule in observation only.

### Losses during a fading momentum trade

After running `python -m finance_ai.fading_leader`, pass its report path to `python -m finance_ai.fading_paths`. The diagnostic verifies the price panel and endpoints, then estimates the lowest net return from the next open through the 21st close using daily closes and 10 bp per side. It misses intraday lows and does not simulate the actual paper entry window.

In the archived study ending December 15, 2026, 17 nonoverlapping fading winners had a median low of −1.70% versus −2.32% for SPY. Nine finished profitable after a negative mark. Only three windows matched the December 17 setup where DBC alone had positive 126-session momentum while falling over 21 and 63 sessions. Their median low was −1.35% and worst low was −8.99%. These small samples cannot establish a loss bound or support changing the trial.

## Direct RSP and QQQ rotation

Run `python -m finance_ai.direct_leadership`. Choose RSP if its adjusted close ratio to QQQ rose over 63 sessions, otherwise QQQ. Trade at the following open every 21 sessions. The equal split either drifts or rebalances each 21 sessions with costs on traded value. Figures are median cumulative percentages over 21 overlapping start dates at 10 bp per side. Each period restarts independently.

| Period | Rotation | Equal split drifting | Equal split rebalanced | SPY | QQQ |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2017–2022 | 129.84 | 102.39 | 102.97 | 86.24 | 126.42 |
| 2023–Dec 17, 2026 | 56.39 | 98.28 | 94.47 | 90.04 | 144.63 |
| Full period | 278.11 | 332.66 | 315.99 | 267.19 | 479.68 |

Reject for paper execution. The recent period lost to both splits and SPY in every schedule. At 30 bp per side full-period rotation returned 238.23% versus 265.72% for SPY. The RSP/QQQ ratio gain narrowed from 10.21% to 8.54% on December 17, leaving the experimental pick unchanged. The 2,756-session historical SIP input digest is `c39e67f99de483bcb6846b5cbe719f3ab04b1089660126648c38395773227b50`.

## Volume on broad rallies below trend

Run `python -m finance_ai.sector_volume`. Require SPY to rise below its 50-session mean and at least five of nine sector ETFs to rise. Confirmation requires five rising sectors above their respective prior 20-session median volumes. Take the first qualifying rally regardless of volume, then skip four signal dates. Measure next open to fifth close with 10 bp per side.

Across 2016–December 17, 2026 the confirmed group had 34 positive SPY outcomes in 54 windows, median +1.033%, versus 33 of 62 and +0.240% otherwise. December 16 qualified first, excluding December 17 from that schedule. A separate exploratory screen requires the prior day to be a broad rally too, with its own spacing. The 19 confirmed repeats had 10 positive SPY results, median +0.515%, and only eight wins against DBC. The groups overlap and volume alone cannot establish buying intent.

The local registration `ef137470156600d326d5d69225b6906dbdfeb91a7f776853e90821f6374f0a82` predicts positive net SPY from December 18 open through December 24 close. Run `python -m finance_ai.sector_volume_forward` on the registering host to check settled sessions. The repeat screen followed inspection of December 17. This is exploratory and cannot authorize trades.

## Does volume improve the rally forecast?

Run `python -m finance_ai.volume_increment` on the December 17 sector panel. The outcome is a positive five-session SPY return after 10 bp per side. After 30 settled observations, fit again at each signal using only completed windows. Compare the smoothed historical positive rate with ridge logistic regression on SPY daily return, distance from its 50-session average and number of advancing sectors. Add the five-sector volume indicator as the sole extra feature. Training data determine scaling, the intercept is unpenalized and the fixed ridge penalty is 4.

| Sample | Scored windows | Base Brier | Price and breadth | With volume |
|---|---:|---:|---:|---:|
| Broad rallies | 86 | 0.24711 | 0.25066 | 0.25344 |
| Consecutive rallies | 32 | 0.25646 | 0.26021 | 0.26333 |

Lower Brier scores indicate smaller probability errors. Removing one signal year at a time from the scored rows shifts the volume minus price difference between −0.00329 and +0.00619 for broad rallies and +0.00014 to +0.00425 for repeats. This checks sensitivity without refitting. These retrospective samples overlap.

December 17 gained 3.30% close to close. Only eight broad episodes rose at least that much, seven with volume confirmation. None of the 62 prior repeat episodes did. Withhold the repeat probability outside this range. Keep the December 18–24 directional registration unchanged for an honest forward check. No paper order rule uses these estimates.

## Premarket headline quality check

Run `python -m finance_ai.headline_review YYYY-MM-DD` for the next session after the prior close plus 16 minutes. This manual snapshot uses assigned headlines in the local ledger, broker asset names and delayed SIP quotes. Each previous session requires passing stock and SPY quotes at all three study boundaries. A name match is a textual check only. The review neither removes assignments nor submits orders.

The December 18 snapshot taken December 17 flagged PEP because the headline named Polenergia and lacked PepsiCo. PEP passed two of five prior sessions, V four, and PFE and DIS five each. These four were comparison observations. SVM matched the SEC subject name but failed the 15 bp opening spread limit in all five prior sessions. Actual event-day liquidity is measured separately.

## Explicit open-market rows in initial Schedule 13D filings

Run `python -m finance_ai.ownership_audit` against the local event database. The audit prints SEC publication to initial feed retrieval delay in seconds. XML inspection occurred later. Only explicitly dated open-market purchase and sale rows in the supported format are counted. Unrecognized formats require manual review. This audit is independent of the original one-symbol-per-issuer study.

The [Array Digital filing](https://www.sec.gov/Archives/edgar/data/821130/000110465926138316/0001104659-26-138316-index.htm) reached the feed about 83 seconds after publication. Its 14 parsed rows included 355,400 shares purchased December 11–17 at a weighted $34.6093, with the latest purchase December 15. AD closed December 17 at $37.41. The CIK also maps to three notes, so this equity was selected manually after the close.

Run `python -m finance_ai.ownership_forward` on the registering host to measure AD versus SPY December 18 open through December 24 close with 10 bp per side on both legs. The registration digest is `0c148cad4747c283220e09e60ca93d0644e794539bb9528e11e894e6a72246ec`. This single exploratory case produces no orders.

### Array opening liquidity

Run `python -m finance_ai.ownership_quotes --watch` locally with the original registration. Alongside the registered daily comparison, independently sample delayed SIP quotes immediately before 09:35 Eastern on December 18 and five seconds before the scheduled December 24 close. Use ask to bid for both funds. Require positive sizes, quote age at most 15 seconds and pair skew at most five seconds. Report spreads above 15 bp as failures while retaining the diagnostic price return. Fees, market impact, distributions and corporate actions are excluded from the quote replay. The entry time differs from the opening auction, so the difference between replays cannot be attributed solely to execution costs.

Prior AD spreads in bp at 09:35 Eastern on December 11, 14, 15, 16 and 17 were 310.85, 293.10, 306.00, 228.74 and 177.86. These are full spreads measured relative to midpoint. Each exceeds the limit. This test does not submit paper orders.

## Form 4 forward basket · December 18–24, 2026

Hypothesis registered before the opening session. An equal-dollar basket of four companies with screened direct purchases will beat SPY from the first adjusted open to the fifth adjusted close. The fixed local registration digest is `defce8ea7371356b633a9e21866619b3155dfd7aaf006be2869b4a45795b6b49`.

Use the subset of original SEC Form 4 filings published from 21:00 UTC on December 17 and screened by 22:20 UTC that day. Require one reporting owner identified as a director or officer, direct common-share purchases within three calendar days, no reported nonderivative code S sale and no affirmative trading plan flag. Code P can include private transactions. SEC download failures and intake delays limit coverage. The cutoff followed inspection of candidates and precedes all measured returns.

| Ticker | Initial weight | SEC accession numbers without dashes |
| --- | ---: | --- |
| ELUT | 25% | 000181877626000007 |
| NEPH | 25% | 000091419026000218, 000091419026000220 |
| SMBK | 25% | 000206240326000009 |
| VIDA | 25% | 000149315226057231 |

Run `python -m finance_ai.form4_forward --watch` on the registering host. Require all five dates for every leg for a final result. The primary calculation charges 10 bp per side on every leg. Additional estimates raise stock costs to 50 and 100 bp per side while SPY stays at 10. These are modeled costs. Actual spreads and fills can differ. This single basket does not place orders or establish repeatability.

### Form 4 quote feasibility

The December 17 pre-entry archive digest is `2e9d7cdf91555e348359b71032ba3df53390a777b451afdf0ae1ee40be90d2e1`. Among December 11–17 SIP observations at 09:35 Eastern, SPY passed five times and each selected stock passed zero times. ELUT had one available quote and NEPH had none within 15 seconds. SMBK and VIDA had five quotes each, with median full spreads of 269.84 and 867.30 bp respectively. Only SMBK among the four supported fractional purchases at review time.

The separate December 18–24 simulation uses the first 09:35 Eastern ask and a bid five seconds before the final scheduled close. Each stock receives $25 of a $100 portfolio. Require tradability, positive quote sizes, age up to 15 seconds, no more than five seconds of skew against SPY and spreads up to 15 bp. Round nonfractional quantities down. Failed stock entries and residual dollars stay in cash. Failed required exits or missing benchmark prices leave performance unmeasured. The comparison excludes fees, distributions, splits and market impact. It does not alter the original daily forecast. Run `python -m finance_ai.form4_liquidity --watch` locally with the pinned pre-entry evidence.

### Later Form 4 matches

A separate exploratory review of filings screened after 22:20 through 22:30 UTC on December 17 uses the same five prior sessions and 15 bp spread cap. The December 11–17 checks sample 09:35 Eastern and five seconds before the close. They do not establish liquidity throughout the session. A paired pass requires valid stock and SPY quotes at both times on one day.

| Symbol | Filings | Available entries | Passing entries | Passing exits | Paired passes |
| --- | ---: | ---: | ---: | ---: | ---: |
| ASYS | 2 | 1 | 0 | 1 | 0 |
| KTTA | 1 | 1 | 0 | 0 | 0 |
| PLUG | 1 | 5 | 0 | 1 | 0 |
| REI | 1 | 3 | 1 | 0 | 0 |

The two ASYS reporting owners disclosed a combined 4,810 shares. No follow-up name enters the frozen basket. The dashboard reads the pinned local evidence via `finance_ai.form4_followup.archived`.

### Is the opening time the problem?

Run `python -m finance_ai.form4_times` with the two archived Form 4 reviews. The replay samples December 11–17 at five fixed Eastern times. Require a positive two-sided quote from the preceding 15 seconds, a spread of at most 15 bp, and at most five seconds of timestamp difference from SPY. Each cell counts successful symbol-day checks, including unavailable quotes in the denominator.

| Eastern time | Original basket | Later group | PFE and DIS |
| --- | ---: | ---: | ---: |
| 09:35 | 0/20 | 1/20 | 10/10 |
| 10:30 | 0/20 | 2/20 | 10/10 |
| 13:00 | 0/20 | 1/20 | 10/10 |
| 15:30 | 0/20 | 4/20 | 10/10 |
| 15:59:55 | 3/20 | 2/20 | 10/10 |

Of the original 100 observations, 46 lacked usable quotes, 50 exceeded the spread cap and one failed timestamp alignment. The only three passes came five seconds before the close. PFE and DIS were chosen for comparison after earlier liquidity checks. Their pass rate is descriptive. These observations are dependent and cover only five days. Keep the entry rule unchanged. The study measures quote availability and quoted spreads, without assuming fills.

### Next-session insider liquidity screen

Run `python -m finance_ai.form4_screen --watch` with the Form 4 collector and local SEC ticker mapping. During the overnight interval starting 16 minutes after the regular close, the screen checks for new filings every 15 minutes until 15 minutes before the next open. Each filing must be published from 15 minutes before the previous session open and screened before the next cutoff. Combine accessions by issuer ticker and require an unambiguous CIK match.

A review candidate must be tradable and fractional at the asset check. Require both the stock and SPY to pass the spread, age and timing tests at five minutes after open and five seconds before close on at least three of the preceding five sessions. This exploratory threshold follows inspection of earlier liquidity failures. It does not authorize orders or change registered portfolios. Ten companies entered the first December 18 screen, all with zero paired passes. The latest report is a snapshot and may change as notices arrive.

### Daily Form 4 comparison

The first complete screen captured by the daily watcher before open minus
15 minutes is final. Later updates remain visible for research. Sessions
without a captured screen are missing observations. The first session
(December 18, 2026) was registered after seeing the empty shortlist.

Each session starts with a simulated $100 split equally among qualifying
stocks. Buy at the SIP ask five minutes after open and sell at the bid five
seconds before close. SPY follows the same schedule. The replay includes
spread costs only and assumes fractional fills. Invalid entries leave that
allocation in cash. Missing held exits or benchmark quotes leave the session
unmeasured. Report cash days separately from invested days. No orders are sent.

Run `python -m finance_ai.form4_daily --watch` alongside the screen.
The local archive under `research_runs/form4-daily-v1` links each quote
record to its frozen screen. The dashboard shows results after close plus
16 minutes, subject to data availability and the watcher running.

### Reporting owners and quote failures

Run `python -m finance_ai.form4_diagnostics` to recover missing reporting owner
IDs for the latest screen. Recovery requires a matching SEC document hash and
parsed fields. The dashboard only reads local records. Keep recovered IDs
separate from the original timestamped decisions. Distinct owners may still
coordinate purchases or participate in one financing.

For the December 18 screen, ASYS, KWY and NEPH each had two distinct owners.
Across ten stocks and ten quote boundaries each, 68 spreads exceeded 15 bp,
25 stock quotes were unavailable or invalid and seven passed. No stock met
the three paired sessions rule. These observations do not establish returns.

### Form 4 footnote context

New matched filings retain notes from the original download. Run
`python -m finance_ai.form4_notes` to recover older notes against each archived
document hash. The dashboard reads only local evidence. It counts owners with
at least one reviewed filing free of the selected employee plan and financing
phrases. Pending lookups do not count. A note linked anywhere in a direct
purchase row can flag the entire filing. Unlinked notes and remarks are
archived separately. Keyword flags can miss arrangements or misread negation.
Recovered context never rewrites earlier decisions.

Both KWY filings in the December 18 screen describe an employee purchase plan.
ASYS had no linked notes and NEPH had price explanations. Neither observation
establishes independent discretion. No eligibility thresholds changed.

### Momentum that expires by the next rebalance

Run `python -m finance_ai.expiring_momentum` with the dollar-filter cache.
At the December 17 close, DBC led over 126 sessions but every fund was flat
or down over 105. The comparison close in 21 sessions is the close 105 sessions
ago. Relative to December 17, IEF needed about +0.603%, DBC +1.302% and
SPY +3.795% to reach zero momentum. Crossing zero alone cannot guarantee
selection. These are conditional thresholds using adjusted prices.

The exploratory replay from 2017 through December 16, 2026 used the first
matching close, then skipped 20 sessions. Enter next open and exit at the
21st close, with 10 bp each side on both legs. Of 32 matching dates, three
non-overlapping outcomes were complete and December 11 remained pending.

| Signal | Leader | Net return | Difference vs SPY | Cash signal at exit |
| --- | --- | ---: | ---: | --- |
| 2018-10-26 | QQQ | -3.57% | -3.18 pp | Yes |
| 2022-08-02 | DBC | +0.07% | +3.95 pp | No |
| 2022-08-31 | DBC | -5.90% | +3.00 pp | Yes |

Mean excess was +1.25 pp with a mean investment return of -3.13%.
Both DBC observations came from the same two-month period. This sample
cannot justify changing the paper strategy. The replay uses opening prices
and cannot establish actual fills in the paper entry window.

### Does negative stock and Treasury correlation improve defensive timing?

Run `python -m finance_ai.bond_hedge` after building the dollar-filter panel.
Every 21 sessions, hold SPY if its 63-session return is positive. Otherwise
hold IEF only if its return over that window is positive and the Pearson
correlation of its 63 daily returns with SPY is negative. Hold idle cash
otherwise. Compare with using cash on every exit and with dropping the
correlation condition. Signals use prior adjusted closes and simulated fills
use next opens. Include liquidation and 10 bp per side unless specified.

The table reports median cumulative returns across 21 starting schedules.
Schedules overlap. The two shorter samples restart from cash. All samples
are exploratory and end no later than December 16, 2026.

| Sample | Correlation rule | Cash on exit | Rising IEF only | Existing momentum | SPY |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2017–2026 | 132.61% | 125.80% | 125.81% | 148.77% | 255.45% |
| 2017–2023 | 64.23% | 63.46% | 62.46% | 61.67% | 134.99% |
| 2024–2026 | 37.60% | 39.05% | 38.03% | 55.71% | 50.24% |
| 2017–2026 at 30 bp | 119.07% | 117.82% | 109.52% | 110.55% | 254.03% |

The rule trailed SPY on all 21 schedules in every comparison. Median maximum
drawdown from 2024 was 10.04% versus 18.75% for SPY. The cash alternative
also had a 10.04% median maximum drawdown.

Separately take the first signal of each defensive type and skip the next
20 sessions within that type. Measure next open to the 21st close after
10 bp each side. Different types may overlap. IEF won 5 of 17 comparisons,
averaging +0.18% versus +1.71% for SPY. Cash won 12 of 26, while SPY
averaged +0.50%. These event averages do not decompose compound returns.

At the December 17 close, SPY had lost 5.59% and IEF had gained 1.44%
over 63 sessions with daily correlation -0.339. The rule selected IEF.
Reject for the paper strategy given the persistent shortfall versus SPY.

### Semiconductor leadership as a signal for QQQ versus SPY

Run `python -m finance_ai.chip_leadership` with Alpaca SIP access. A rise
in SOXX relative to XLK over 63 sessions using adjusted closes selects QQQ.
Otherwise hold SPY. Use the following open, carry unchanged positions and
rebalance every 21 sessions. Sell at the last complete block's closing price.
Data end December 17, 2026. Partial trailing blocks are excluded, so dates
vary by schedule. Figures are median cumulative returns across 21 overlapping
start offsets, with 10 bp per side unless specified.

| Period | Rule | SPY | QQQ | Drifting 50/50 | Wins vs SPY | Wins vs 50/50 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2017–2026 | 315.43% | 267.08% | 462.52% | 364.03% | 21 | 1 |
| 2017–2023 | 164.07% | 131.83% | 244.36% | 187.77% | 21 | 0 |
| 2024–2026 | 53.89% | 54.93% | 59.08% | 57.37% | 10 | 3 |
| 2017–2026 at 30 bp | 268.32% | 265.61% | 460.28% | 362.18% | 12 | 0 |

Two hindsight controls examine timing. Set the starting QQQ weight to the
fraction of blocks spent in QQQ and let both holdings drift. The rule lost
all 21 full-period comparisons. Separately rotate the sequence of decisions
by each nonzero block offset, preserving block counts and recomputing costs
because the endpoint switch can change. The rule beat a median 35.04% of
rotations. These are descriptive controls on reused history.

The December 17 SOXX/XLK ratio was down 4.03% over 63 sessions, indicating
SPY. The full-period premium over SPY is consistent with exposure to QQQ.
Reject the timing rule for paper execution.

### Can earlier relative returns predict QQQ minus SPY?

Run `python -m finance_ai.chip_forecast`. Fit ridge regression to 21- and
63-session changes in SOXX/XLK, XLK/SPY and QQQ/SPY. Use at least 36
non-overlapping training blocks. Each target measures QQQ minus SPY from
the next open to the open 21 sessions later. The last training exit is the
forecast day's open. Scale inputs using training statistics only, center
the target and penalize squared coefficients with the sample count.
Select QQQ for a positive forecast and SPY otherwise.

Use the preceding semiconductor replay conventions, including liquidation
at the last complete block's close. Forecast scoring separately requires a
completed open-to-open target. Daily evaluation windows overlap. Compare
mean squared error with predicting the mean of the same training targets.
Positive error changes mean worse accuracy. The 21 schedules share data.

| Sample | Model | SPY | QQQ | Passive 50/50 | Error change |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2020–2026 | 182.86% | 141.80% | 205.29% | 172.85% | +4.46% |
| 2020–2023 | 81.17% | 51.22% | 86.59% | 68.70% | +4.07% |
| 2024–2026 | 50.86% | 54.93% | 59.08% | 57.37% | +5.27% |

Returns are cumulative medians at 10 bp per side. At 30 bp the full
sample returned 175.05% versus 140.83% for SPY and 204.07% for QQQ.
The median schedule spent 95.12% of blocks in QQQ. Only one of 21 beat
holding QQQ at 10 bp. The model missed the passive split on 17 of 21
recent schedules. The history was already explored in earlier studies.

The December 17 forecast was +0.268 percentage points against a training
mean of +0.429. Moving the last training exit back zero through 20 sessions
gave +0.151 to +0.968 points. This range measures sensitivity to training
dates, with no probability interpretation. Reject for paper execution.

### Opening comparison for December 17 signals

The local registration under `research_runs/open-comparison-v1` has digest
`bfc819635832420be29f7a088f365d709b73f6b0f3da6eb83ce650bf6263d8d8`.
Run `python -m finance_ai.open_comparison --watch` with that archive. The
Windows research launcher includes the job when registration exists.

Use the December 18, 2026 ask and January 21, 2027 bid at five minutes
after each open, 21 sessions apart. Compare DBC (paper target), IEF
(cross-market alternative), QQQ (regression selection), SPY and an initially
equal QQQ/SPY allocation. The fixed comparison charges 10 bp per side
in addition to crossing spreads. Each interim bid is a hypothetical
liquidation, with no rebalancing. Use delayed SIP quotes strictly before
each boundary, at most 15 seconds old, 15 bp wide and 10 seconds apart.
An invalid entry invalidates the whole study. Missing marks stay missing.
Transport failures retry. The watcher can recover earlier observations
after sleep while historical quotes remain available.

This is a price-only comparison. Flag any split or distribution before
interpreting gaps. It cannot recover missed broker fills or make orders.
The local observer uses a separate archive from the 63-session allocation
study. Preserve it separately during any future host migration.

#### Supplemental cash distributions

The opening comparison watcher checks corporate actions on new observations
and at six-hour intervals while active. The separate `actions.json` cache
covers a 90-day buffer on each side to capture delayed processing. The
primary price-return series remains unchanged.

Count ordinary cash dividends only when entry date < ex-date <= mark date.
Divide the gross per-share cash amount by the entry ask including modeled
buy costs. Average the two component accruals for the equal split. Do not
reinvest or credit the paper account. Hold the supplement for manual
review if events are duplicated, special, or noncash. Late corrections
can change the estimate. After the watcher finishes, run
`python -m finance_ai.open_distributions` to refresh the cache when due.
See the [SEC ex-dividend date explanation](https://www.investor.gov/introduction-investing/investing-basics/glossary/ex-dividend-dates-when-are-you-entitled-stock-and).

### Supplemental review of public officials with name suffixes

The Public official trades workspace separately checks reports with a comma
and Jr., Sr., II, III or IV after the official's name. The original policy
and registered cohort stay unchanged. A secondary report does not establish
who owned the shares or when a trade took place.

Run `python -m finance_ai.official_suffix_timing` for a retrospective check.
For premarket reports received during the regular session, compare an
infeasible entry five minutes after opening with an entry one minute after
local receipt. Exit five minutes before close. Require paired SIP quotes
within 15 seconds, spreads at most 15 bp and timestamps within five seconds.
Use the ask for entry and bid for exit with another 10 bp each side for
both the stock and SPY. An invalid boundary leaves the comparison unmeasured.

Three December 17 matches arrived after the six-hour limit. The TSLA and BE
receipt-based outcomes trailed SPY by 1.028 and 2.696 percentage points.
These reports shared one receipt time and were used to develop the parser.
They do not provide independent forward evidence.

### December 18 opening feed comparison

Run `python -m finance_ai.open_feed_check` alongside the local opening
registration and first quote archive. Compare DBC and SPY asks from
historical IEX and SIP at each minute from 09:35 through 09:44 Eastern,
then five seconds later. Each feed must meet the entry limits. Require
all four timestamps within ten seconds. Report IEX ask divided by SIP
ask minus one in basis points, and DBC minus SPY for the relative gap.

All 20 checks matched. The median relative gap was -0.070 bp on the minute
and -0.070 bp five seconds later. At 09:40 the SPY IEX ask was $717.26
versus $716.75 on SIP, a 7.115 bp difference. That difference disappeared
five seconds later. At 09:42 the DBC ask premium of about 3.43 bp persisted
on the recheck. This was one session of sampled historical quotes, with
no paper fills. Quoted prices can differ from execution prices.

For the separate Form 4 basket at 09:35, full spreads were 194.2 bp for
ELUT, 655.7 bp for SMBK and 950.4 bp for VIDA. NEPH lacked a fresh quote.
SPY passed at 0.28 bp. The screened simulation kept all four allocations
in cash. The original daily-bar basket continues independently.

### Why event assessments stop before paper execution

Run `python -m finance_ai.event_gates` for a read-only audit using the current
environment's category list and score threshold. Count v5 assessments only
when the event version still matches the latest impact estimate. Multiple
symbol assessments can refer to the same event. The dashboard caches the
summary for five minutes.

The deterministic score before vetoes is capped at 0.82 and equals 0.38
plus impact divided by 400 plus 0.08 for surprise language or 0.03 otherwise.
A 0.65 threshold thus requires 76 or 96 impact points respectively. The
hypothetical immediate-receipt count adds back the estimated freshness
penalty, capped at 20 impact points. Stored scores are rounded and clipped.
This estimate holds other inputs fixed, does not reconstruct historical
quotes, and never changes recorded decisions.

During the December 18 morning audit, 211 latest-version assessments matched
enabled categories. The highest potential score was 0.63125. Removing
estimated latency put two above threshold. Both had stale-event and quote
restrictions at actual receipt, and one lacked confirmation. This cannot
establish whether either would have qualified earlier.

#### First sighting versus later versions

For cases below the cutoff that cross it under zero delay, the audit now
uses the first stored event version as an intermediate checkpoint. It
recomputes the delay penalty at that time, holding the latest content
fixed. This hypothetical is for diagnosis only. An earlier listing can
lack the later article body or publication timestamp. Count only successful
polls of that provider begun after publication and completed before first
receipt. Poll counts cannot identify when a publisher indexed a page.

On December 18 both apparent opportunities were third versions of White
House pages. Doral Declaration was first recorded 256.7 minutes after
publication, with no intervening successful polls. Its third version
followed 26.9 minutes later. The January page titled 365 Days of Wins
was more than 329 days old on first receipt. Neither would have reached
the 0.65 cutoff by eliminating the interval between the first and third
versions. Removing all latency overstates what article processing alone
can achieve.

### White House retrieval priority (December 18, 2026)

The [news listing](https://www.whitehouse.gov/news/) supplied ten timestamps that matched archived article publication times to the second. The listing was already ordered, so this sample demonstrates agreement only. It cannot establish faster detection or better returns.

Within each URL month the collector checks recent announcements first, treating unknown times as 15 minutes old for sorting only. The two-article budget and cache rotation remain in place. Only article metadata can set publication time. A standalone poll returned 11 links, ten hints and two verified publication times. Measure first observation delay on future releases before changing any trading threshold.

### Opening delay sensitivity, December 14 through 18

Run `python -m finance_ai.opening_quotes --through 2026-12-18`. For each start, scan forward one second at a time until both quotes pass at that second and five seconds later. Compare DBC ask divided by SPY ask at the recheck against the same ratio at the first qualifying recheck from 09:35 Eastern. Positive values mean DBC became relatively more expensive. All three starts passed immediately on each day.

| December | One minute later (bp) | Five minutes later (bp) |
| --- | ---: | ---: |
| 14 | -14.128 | -14.031 |
| 15 | 4.998 | 3.998 |
| 16 | -9.596 | -24.378 |
| 17 | -2.319 | -15.850 |
| 18 | -9.293 | -10.966 |

December 18 had zero local poll starts in the window. Historical IEX quotes passed together on 583 of 600 seconds. DBC had 17 invalid or stale observations. Both passed twice on 568 of 595 possible starts. These are overlapping samples of displayed prices, with no simulated fills or trial credit. Five days cannot establish a timing advantage. Keep the trial schedule fixed and record actual start delays when comparing results.

### Can one sector flip the afternoon choice?

Run `python -m analysis.afternoon_margin` from the project root after preparing the 63-session afternoon archive above. The alternative buys SPY whenever exactly five or six sectors beat SPY in the morning. On these days a single sector could reverse the original selection. All other choices and the 13:00 ask to 15:50 bid convention stay fixed.

| 2026 period | Switches | Improved | Original mean (bp) | Alternative mean (bp) | Alternative minus SPY (bp) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sep 17 to Nov 16 | 8 | 3 | 2.653 | 1.733 | 4.107 |
| Nov 17 to Dec 16 | 4 | 3 | -12.748 | -11.520 | -3.509 |
| All 63 afternoons | 12 | 6 | -2.236 | -2.474 | 1.689 |

Means include unchanged afternoons. The fallback lost 0.238 bp per session relative to the original. Removing its single most favorable switch left a loss of 0.634 bp per remaining session. Both periods had already been examined during earlier research, so this is exploratory. The recent improvement rests on four switches. Keep the original observation rule and leave the paper portfolio unchanged.

### What excluded the December 18 insider basket?

Run `python -m analysis.form4_constraints` from the repository root with the December 18 screen archive. For each of ten issuers and five prior sessions, compare the 09:35 and 15:59:55 Eastern SIP quotes with SPY. The audit verifies each stored file digest and checks timestamps and prices. It assigns the first applicable reason in this order — benchmark failure, unavailable stock quote, spread above 15 bp, then timestamp separation above five seconds.

| Observation | Unavailable | Wide spread | Passed |
| --- | ---: | ---: | ---: |
| Opening | 22 | 28 | 0 |
| Closing | 3 | 40 | 7 |

Each row counts 50 stock-session observations. No benchmark failures or additional timing exclusions occurred. In 23 opening observations the recorded ask allowed at least one share at an illustrative $25 budget before fees. Twelve of those observations involved stocks without fractional support. Requiring both quotes to pass and one share to fit the budget on at least three of five days added zero stocks. These observations concern the ten screened names only. The later recovered SCWO filing was outside this sample. No basket or broker settings changed.

### Later Form 4 quote windows

Run `python -m analysis.form4_midmorning` with historical SIP access. The ten issuers above were sampled again at 10:30 and 15:50 Eastern on the same five days. The screen keeps the 15-second age limit, five-second maximum difference from SPY and 15 bp maximum full spread. Each batch stores the last quote before the boundary for each symbol in a separate local archive.

| Time | Wide spread | Unavailable | Passed |
| --- | ---: | ---: | ---: |
| 10:30 | 28 | 21 | 1 |
| 15:50 | 25 | 24 | 1 |

Only PLUG on December 16 at 10:30 and NBBK on December 11 at 15:50 passed. Neither passed both boundaries. The separate December 18 morning sample had seven wide spreads and three unavailable quotes. Single-symbol queries reproduced both historical passes and the December 18 NEPH and PLUG failures. These fixed snapshots cannot rule out opportunities between samples. Keep the current schedule. This study uses historical observations only.

### December 18 SEC recovery and Delta comparison

The [December 18 daily index](https://www.sec.gov/Archives/edgar/daily-index/2026/QTR4/master.20261218.idx) contained 662 distinct Form 4 accessions. Local intake covered 26. Run `python -m analysis.form4_index` to review missing filings linked to the first 500 records of the local SEC ticker file. This convenience sample depends on local file order and existing intake. It has no claim to represent all issuers. Check each issuer against its document because owners also appear in the index. Of 90 candidate pairs, 88 distinct filings across 39 issuers verified and two failed identity checks. None passed the direct-insider screen. The two archives together covered 114 of 662 accessions. Recovery uses actual check times and leaves frozen decisions unchanged.

[Delta filing 0001193125-26-503585](https://www.sec.gov/Archives/edgar/data/27904/000119312526503585/0001193125-26-503585.txt) reports six indirect purchases totaling approximately $308.4 million at the reported prices. Berkshire Hathaway is the reporting owner. The filing identifies National Indemnity as the holder. The acceptance timestamp was December 18 at 20:54:04 Eastern, after Friday's trading session.

This discretionary selection from the recovered set is exploratory. The [fixed registration](../analysis/dal_owner_registration.json) predicts DAL beats both SPY and JETS from the December 21 adjusted open through the December 28 adjusted close. Charge each instrument 10 bp per side and separately stress DAL at 50 bp per side. JETS provides an industry comparison and may include DAL. One case cannot establish a repeatable return or attribute a move to the filing.

Run `python -m analysis.dal_owner` for the latest score with historical SIP and paper calendar access. Add `--watch` for updates every 15 minutes until completion. Missing daily observations can be retrieved on a later run. This comparison sends no orders and does not modify the Form 4 basket or the paper trial.

### Recovering missing Form 4 filings after a collection gap

Run from the project root with an SEC contact configured and the local ticker mapping in place.

```sh
python -m analysis.form4_recover 2026-12-18 --limit 0
python -m analysis.form4_recover 2026-12-18 --limit 40
python -m analysis.form4_recovery_report 2026-12-18 --notes
```

Use a completed Eastern calendar date. The first command checks distinct accession coverage and can download the daily index. The second attempts at most 40 missing filings. Run one recovery at a time. Existing archives are checked before requesting more documents. A rate limit, access denial or three consecutive network failures stops the batch. Some filings may remain unresolved. The report reads both archives for coverage and classifies only the recovery archive. Omit --notes to skip fetching transaction-linked footnotes.

Multiple index rows can refer to one filing. The recovery checks the header accession and requires the XML issuer to appear in the index group. Only unique ticker-to-issuer matches qualify for direct purchase review. The reported amounts for rows without direct purchases sum the non-derivative code P acquisitions, which may include securities other than common shares. A missing note does not establish an open-market purchase. SEC acceptance dates are used for transaction age. The actual later review timestamp controls when the evidence became available to this project.

This research archive is separate from live intake. Never count a recovered filing as a prior observation or revise a frozen forecast with it. The recovery does not submit orders.

### Liquidity of December 18 recovered insider purchases

Run `python -m analysis.recovered_liquidity` with the local recovery archive, ticker mapping and Alpaca paper and historical data access. This separate review accepts unique direct-screen filings from 09:15 Eastern on December 18 observed before 09:15 Eastern on December 21. It uses the same five prior sessions as the regular screen. A stock needs three sessions where both the opening and closing quotes pass the spread, age and SPY synchronization checks. New evidence collection closes at the cutoff. A later replay uses cached quotes only.

The first eight companies reviewed were ASTI, AWRE, DFH, FMAO, GLXZ, LAC, SCM and THM. None of the 40 opening observations passed. Only DFH had passing closing observations, three of five. Two separate FMAO owners reported purchases totaling $55,837.78. That agreement did not overcome the lack of qualifying quotes. This is an interim sample while the index is being recovered. No order or change to the frozen Monday basket follows from this analysis.

### Same-day purchases by distinct reporting owners

All 662 distinct Form 4 accessions in the [December 18 SEC index](https://www.sec.gov/Archives/edgar/daily-index/2026/QTR4/master.20261218.idx) were accounted for, including 26 from regular intake and 636 recovered later. The purchase screen produced 29 filings across 26 issuers. The separate recovered liquidity screen begins at 09:15 Eastern, excluding earlier ELUT and LIS filings. None of its 24 issuers passed a paired session out of five.

For the full index, count distinct reporting owner CIKs per issuer and transaction date after applying the direct purchase screen separately to each transaction. Distinct identifiers cannot prove independent decisions. Exclude ambiguous ticker mappings. Two issuers had multiple buyers.

| Issuer | Purchase date | Owners | Shares | Reported value |
| --- | --- | ---: | ---: | ---: |
| CLNE | Dec 18 | 3 | 75,000 | $85,525.50 |
| FMAO | Dec 17 | 2 | 1,808 | $55,837.78 |

CLNE combines one live-intake accession with two later recoveries. All five accession numbers appear in the [frozen comparison](../analysis/owner_clusters_registration.json). The rule was selected after seeing FMAO and before the forecast window, so the comparison is exploratory. Measure equal initial dollars against both SPY and IWM from the December 21 adjusted open through the December 28 adjusted close, including 10 bp each side. Stress stock costs at 100 bp each side. Daily prices do not demonstrate tradability. Both stocks failed all five prior opening quote checks. This registration leaves the paper trial and original insider baskets unchanged.

Run `python -m analysis.owner_clusters` to score available days with Alpaca historical access. Use `--watch` to check every 15 minutes. The first measurement is due December 21 at 16:16 Eastern. Orders are disabled for this comparison.

### December 18 momentum sensitivity to the reference date

Run `python -m analysis.momentum_roll` with the paper calendar and adjusted historical SIP bars. The archived 182-session input digest was `e590be28eb700469912d7a7e5f0bb8cd412e30f8c6625ae700b08e005bceb758`. Daily rankings use the frozen 126-session rule. They describe hypothetical fresh decisions, not actual rebalances.

Across the last 21 completed sessions, DBC led 12 times, cash was selected eight times and EFA led once. DBC led on every close from December 8 through December 18. Friday's return from June 22 was +6.421% for DBC. IEF was second at -0.883%. Holding the reference prices and all other closes fixed, reducing DBC's final close by about 6.034% would eliminate its positive return and select cash. This threshold is neither a loss limit nor a forecast.

Append 21 copies of Friday's closing prices for every fund. DBC remains selected for 19 additional sessions. At offsets 20 and 21 the reference dates become July 21 and July 22, and all eight returns are nonpositive. The frozen rule selects cash in both cases. Future prices will change these rankings. The paper trial still follows its registered schedule and requires live quote checks.

### Portfolio test of skipping expiring momentum

Run `python -m analysis.expiry_veto` with the dollar-filter SIP cache. Skip the positive 126-session winner when all eight funds have nonpositive 105-session returns. This is the cash decision implied by 21 unchanged closes. Compare the resulting strategy with the original and with buying SPY. Each of 21 overlapping schedules starts independently, trades at the next adjusted open every 21 sessions, retains unchanged positions and liquidates at the final close. Cash earns zero. Drawdowns use daily closes. Costs apply at each buy and sale.

| Period | Cost per side | Wins / ties / losses vs original | Median cumulative gap vs original (pp) | Wins vs SPY | Median cumulative gap vs SPY (pp) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2017 through Dec 11, 2026 | 10 bp | 11 / 3 / 7 | +0.915 | 1 | -107.690 |
| 2017 through Dec 16, 2026 | 10 bp | 12 / 3 / 6 | +1.618 | 2 | -104.056 |
| 2017 through Dec 16, 2026 | 30 bp | 12 / 3 / 6 | +2.558 | 0 | -146.067 |

The only affected entries since 2023 were December 14 and 16, 2026. Neither had a full holding period, so the first row ends before both. At 10 bp through December 16 the filter improved maximum drawdown on four schedules, tied on eleven and worsened six. These schedules share market history. They are not independent trials. The historical benchmark shortfall and lack of recent completed examples argue against changing the prospective trial. No broker fills were used.

### Which holdings contributed to the momentum shortfall?

Run `python -m analysis.holding_attribution` using the same multi-year dollar-filter cache as the cash filter above. Each overnight gap belongs to the holding before the opening trade. Each open-to-close move belongs to the new holding. Subtract SPY over matching intervals and account separately for extra round trips. All 63 schedule and period combinations reconcile to simulated relative terminal wealth. Values below are mean contributions to 100 times the natural log of the wealth ratio across 21 overlapping schedules. They are not cumulative percentage-point returns.

| Period | Overnight | Open to close | Extra costs at 10 bp per fill |
| --- | ---: | ---: | ---: |
| 2017–2022 | +0.57 | -37.34 | -5.50 |
| 2023–Dec 16, 2026 | +6.29 | +0.46 | -3.09 |
| Full | +8.11 | -35.94 | -8.68 |

TLT contributed -35.47 over the full period, including -30.35 overnight. The model never selected TLT in the later period. DBC contributed +15.85 in the earlier period and -11.39 in the later period, including -23.20 overnight and +11.80 during regular hours in the later period. Each period restarts with fresh schedules.

After inspecting the results, remove TLT and rerank the other seven funds. At 10 bp per fill this improved 19 of 21 full-period schedules by a median 28.84 cumulative percentage points across all schedules. Only two beat SPY and the median paired gap to SPY was -75.47 percentage points. At 30 bp none beat SPY. Recent schedules were unchanged. This retrospective exclusion does not justify changing the prospective trial.

### Require momentum in both trading sessions

Run `python -m analysis.dual_session` after the dollar-filter cache and December 18 momentum roll archive are available. Rank the eight funds by the lower of their compounded overnight and regular-session returns over 126 completed trading days. Require both to exceed zero with a 1e-12 tolerance, otherwise hold cash. Resolve ties alphabetically. Hold across full days, trade at the next open every 21 sessions and liquidate at the final close.

| Dates | Wins vs original | Wins vs SPY | Median cumulative gap vs SPY (pp) | Median maximum drawdown improvement vs SPY (pp) |
| --- | ---: | ---: | ---: | ---: |
| 2017–2022 | 13 | 0 | -59.35 | -4.43 |
| 2023–Dec 16, 2026 | 2 | 1 | -43.56 | -4.38 |
| Full period | 4 | 0 | -155.58 | -6.08 |

Each row uses 21 overlapping start schedules at 10 bp per fill. Negative drawdown improvements mean deeper losses. At 30 bp the rule never beat SPY in any period. On December 18 DBC still ranked first with +0.249% overnight and +6.157% during regular sessions. This exploratory rule failed both the full-period benchmark and median drawdown comparisons. Leave the registered trial unchanged.

### Initial entry coverage

Run `python -m analysis.initial_coverage` while the trial is armed. The command caches the broker calendar through 90 days ahead in the ignored research_runs directory. The dashboard reads this cache and the local ledger once a minute while open. Rerun the command to refresh calendar changes. The audit uses the broker calendar and clock, the saved trial window, and local decision, order and ingestion journals. It includes only full windows after arming through the first trial session. A missing decision differs from an explicit cash target. Orders with positive filled quantity include partial fills. Restrictions are grouped by session and may have occurred outside the window.

For December 14–18, 2026, all five openings had zero recorded ingestion starts during the window and zero trial decisions, orders or fills. Only December 17 and 18 had recorded restrictions. The journal alone cannot determine the cause of a silent interval. Do not count these openings as intentional cash positions, investment returns or completed paper sessions.

### Owner study quote check

Run `python -m analysis.owner_quotes` with the research environment after the 16-minute data delay. The local research launcher runs this with `--watch` every 15 minutes until complete. It can recover both historical snapshots after downtime. Check `research_runs/filing-quotes-v2/complete.json` for final results. This secondary check uses December 21 at 09:35 and December 28 at 15:55 Eastern. It compares equal initial dollars at displayed asks then bids against each benchmark. Missing quotes suppress the whole affected comparison. Spreads over 15 bp or timestamps more than five seconds from SPY flag diagnostic results. Only quotes within the prior 15 seconds qualify. Raw quotes omit dividends, corporate actions, depth and fill uncertainty. Keep the original adjusted bar studies unchanged.

The December 18 same-day rehearsal (`--rehearsal`) predates selection and cannot measure predictive performance. DAL and both benchmarks passed at both samples. CLNE spreads exceeded 80 bp at both samples and FMAO lacked a usable entry quote.

### December 18 commodity momentum context

Run `python -m analysis.dbc_context`. DBC alone had a positive 126-session return among the eight funds. Compare adjusted next-open to open 21 sessions later using the January 2016 through December 16, 2026 archive. Charge 10 bp each side for both funds and stress DBC at 30 bp. The earliest eligible trade starts each sample, skipping entries before its exit and repeating. Each row starts independently.

| Condition | Overlapping signals | Non-overlapping wins | Median excess vs SPY (pp) | Worst excess (pp) | Stress median (pp) |
| --- | ---: | ---: | ---: | ---: | ---: |
| DBC alone positive | 55 | 4/5 | 3.317 | -13.768 | 2.914 |
| DBC selected and SPY nonpositive | 134 | 6/9 | 7.153 | -19.123 | 6.704 |
| Any DBC selection | 525 | 16/31 | 0.372 | -14.933 | -0.032 |

All five earliest eligible non-overlapping matches occurred in 2022. Restarting the sampling rule at each of the first 21 matching signals moved the median from -1.472 to +8.659 percentage points. Across all 55 overlapping matches DBC beat SPY 34 times. These returns share price observations. Conditioning on the current signal is exploratory, and opening prices differ from paper execution five to fifteen minutes later. Keep the existing paper allocation unchanged.

### Opening window replay for the five DBC matches

Run `python -m analysis.dbc_quotes`. Sample historical SIP quotes just before 09:35, 09:40 and 09:44 Eastern on each entry and exit date. Require positive displayed size, age up to 15 seconds, at most 15 bp spread and at most 10 seconds between quotes. Cross both funds from ask to bid and apply the ratio of adjusted to raw open returns to account for corporate actions. All five windows had complete quotes.

Median DBC excess over SPY in percentage points was 3.375, 3.558 and 3.451 respectively at matched times. Adding 20 bp per DBC fill and taking the least favorable of nine time combinations per period gave 7.089, 11.613, -14.138, 2.749 and 0.720 pp in chronological order. Median 2.749 pp. This deliberately adverse sensitivity check uses hindsight. It does not simulate fills, queue position or missed sessions. These are the same five 2022 periods, with no additional independent observations. Date selection remains a larger concern than minute selection.

### Earlier market cycles

Run `python -m analysis.early_cycles`. The eight funds share 2,746 Alpaca calendar sessions from February 6, 2006 through 2016. Use Yahoo Finance daily chart data for this older period, scaling opens by adjusted close divided by raw close. The 2016 overlap check against Alpaca showed median absolute daily return differences of 0 to 2.58 bp across funds and a maximum of 51.45 bp for SPY. Keep the sources separate. Adjustments are retrospective and the universe was selected later.

Through 2015, 231 DBC selections had complete 21-session outcomes. None matched the sole-positive condition. Of 16 non-overlapping DBC trades, 10 beat SPY with median excess 2.24 percentage points at 10 bp per fill.

For the full rotation strategy, start each period afresh at 21 successive session offsets. Compare cumulative returns after liquidation with cash earning zero. Schedules overlap heavily.

| Period | Median strategy return | Median SPY return | Wins at 10 bp | Wins at 30 bp |
| --- | ---: | ---: | ---: | ---: |
| Aug 2006 through 2015 | 102.76% | 90.57% | 13/21 | 7/21 |
| Aug 2006 through 2008 | 65.19% | -27.02% | 21/21 | 21/21 |
| 2009 through 2015 | 30.02% | 173.89% | 0/21 | 0/21 |

Returns use 10 bp per fill. An exploratory variation holds SPY whenever its previous close exceeds its trailing 200-session average at rebalance. At 10 bp it beat SPY on 16/21 schedules over 2007 through 2015, 0/21 over 2017 through 2022 and 7/21 over 2023 through December 16, 2026. Later windows use the Alpaca panel. Reject this variation for paper deployment. These retrospective comparisons provide no independent validation of the December signal.

### Weekly credit recovery check

Run `python -m analysis.weekly_credit`. Compare holding SPY unless its 126-session adjusted return is negative with requiring a simultaneous five-session decline in the HYG/IEI ratio before switching to the momentum selection. This ratio also reflects interest rates. Decisions use prior closes and rebalance every 21 sessions at the next open. The older Yahoo panel starts July 2007 for warmup. The Alpaca SIP panel starts January 2016 for warmup. Compare 21 staggered schedules after liquidation.

| Evaluation | Credit rule wins vs equity rule at 10 bp | Wins vs SPY at 10 bp | Wins vs SPY at 30 bp |
| --- | ---: | ---: | ---: |
| 2008 after warmup | 0 | 21 | 20 |
| 2009 through 2016 | 16 | 3 | 2 |
| 2017 through 2022 | 19 | 1 | 0 |
| 2023 through December 18, 2026 | 21 | 4 | 2 |

December 18 had SPY down 1.72% over 126 sessions and HYG/IEI up 0.70% over five. The credit rule would choose SPY. Reject this override given weak benchmark performance.

A secondary check takes the earliest non-overlapping 21-session open-to-open DBC selections with SPY nonpositive and the weekly ratio flat or up. DBC won 4/5 in the older sample and 5/7 in the later sample, unchanged at 30 bp per DBC fill versus 10 bp for SPY. The stressed worst gap was -12.91 percentage points. Five entries came from 2008, six from 2022 and one from March 2026. This broader condition differs from requiring all seven other funds to be nonpositive. The concentration and retrospective selection limit inference.

### Supplemental purchase headlines

The local research launcher starts `python -m finance_ai.purchase_context` every time it finds the collector absent. The process polls Google News every 15 minutes for secondary coverage over the previous 30 days. It looks for direct purchase wording and possessive forms naming a company from the existing 14-name list. See Public official trades > Additional purchase headlines. The separate purchase-context.sqlite3 archive preserves first observation by URL. An empty result does not establish absence of a trade. These unverified mentions never enter the registered attention study or order path.

### Trial polling delays

Run `python -m analysis.trial_latency` locally to measure elapsed time before the worker reaches the trial check. The report reads stage timestamps and completed provider intervals since launch. A check can occur while the market is closed and says nothing about submission or fills. Long gaps include suspend time and cannot establish why a poll was missed. Provider totals include other writers and should not be summed into a cycle duration.

On December 20 the first 42 recorded checks had a median 23.89 seconds from cycle start and a maximum of 217.15 seconds. Two gaps between checks exceeded 600 seconds, the longest about 13.5 hours. No observed pre-check cycle duration alone explained those gaps. Keep the reconciliation and supervision checks in place.

### Windows sleep evidence

The Paper trial opening history compares each completed entry window with the 256 most recent Windows Power Troubleshooter wake records on the dashboard host. Only a single recorded interval covering the full window counts as full overlap. Missing evidence cannot establish uptime. When the dashboard and worker run on different machines, these records describe only the dashboard host. The read-only check caches time pairs in memory for 15 minutes and does not change sleep settings.

December 14 through 18, 2026 each showed full overlap, zero poll starts and no decision. The local worker cannot submit during sleep. A later replay cannot restore those paper entries. Private hosting remains review-only.

### SPY with a conditional commodity switch

Run `python -m analysis.commodity_switch`. Hold SPY unless DBC leads the positive 126-session rotation, SPY is flat or down over that interval and the five-session HYG/IEI ratio is flat or rising. Use the weekly credit panels and previous close information. Compare 21 staggered schedules against acting at the first qualifying next open. The latter checks daily while holding SPY and locks each DBC selection for 21 sessions before reconsidering. Repeated selections extend the holding without another fill. Liquidate at the final close, including incomplete holdings.

| Period | Scheduled wins over SPY out of 21 | First signal | SPY | First signal at 30 bp | SPY at 30 bp |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2008 through 2016 | 20 | 100.85% | 84.07% | 93.75% | 83.33% |
| 2009 through 2016 | 0 (21 ties) | 191.22% | 191.22% | 190.05% | 190.05% |
| 2017 through 2022 | 10 | 149.87% | 87.48% | 137.21% | 86.73% |
| 2023 through Dec 18, 2026 | 0 (12 ties) | 89.55% | 98.66% | 86.54% | 97.87% |
| 2017 through Dec 18, 2026 | 8 | 376.98% | 275.08% | 347.41% | 273.59% |

Cumulative simulated returns charge 10 bp per fill unless specified. These overlapping comparisons were chosen after inspecting historical results. First-signal switches and renewals occurred in only 2008, 2022 and 2026. The last began December 4 and was still incomplete at the cutoff. The 2008 through 2016 first-signal drawdown reached 54.62% versus 52.45% for SPY. Recent underperformance and sensitivity to start dates preclude promotion. No order or forecasting policy changed.

### Fresh 63-session starts

Run `python -m analysis.trial_windows`. Restart both strategies at every possible open with 63 complete sessions available. Rotation rebalances every 21 sessions. The challenger starts in SPY unless the prior close qualifies for the conditional commodity switch above. It checks daily while in SPY. Use adjusted opens and liquidate at the last close. Results below charge 10 bp per fill. A trigger means DBC qualified at entry. Disjoint rows take the earliest qualifying window then skip every start through its final session.

| Sample | Windows | Rotation wins vs SPY | Switch wins vs SPY | Switch ties |
| --- | ---: | ---: | ---: | ---: |
| 2008 through 2016 | 2,205 | 881 | 102 | 2,047 |
| Earlier triggers | 56 | 48 | 43 | 0 |
| Earlier disjoint triggers | 2 | 2 | 2 | 0 |
| 2017 through December 18, 2026 | 2,443 | 1,109 | 170 | 2,153 |
| Later triggers | 56 | 29 | 35 | 0 |
| Later disjoint triggers | 4 | 1 | 2 | 0 |

The two early disjoint triggers occurred in 2008, three later ones in 2022 and one in March 2026. At 30 bp per fill the switch won three of six disjoint comparisons. An additional loss-stop check on trigger starts uses the first closing mark at or below 75% of initial wealth and measures SPY through that close. At 10 bp it shortened seven early switch windows and one early rotation window, with no change in win counts. None of the disjoint starts stopped early. This approximation omits intraday stops, missed windows and broker fill uncertainty. Overlapping windows share outcomes. The evidence does not support changing the paper trial.

### Prospective commodity comparison

Registered December 20 before the December 21, 2026 open. The last of 63 scheduled sessions is March 23, 2027. The December 18 signal selected DBC for both strategies. Use `python -m analysis.commodity_forward` for a single refresh or the local research launcher for 15-minute polling. This is a separate simulation with no orders, account reads or dependence on a paper fill.

The challenger starts fresh and follows the first-signal rule above. Compare against the original 21-session rotation and SPY using adjusted SIP opens and closing liquidation marks. Require strict outperformance of both at both 10 and 30 bp per fill. The worker waits 30 minutes after each close and saves the next call, observation time, panel digest and cumulative scores in `research_runs/commodity-forward-v1`. Previously recorded calls stay fixed even if the vendor revises adjusted prices. Missing days can be reconstructed. Any input first recorded at or after the next open disqualifies a prospective pass, even during a holding period. Results use theoretical fills and omit intraday paper stops. A single successful comparison cannot establish a persistent edge.

The commodity tracker verifies each temporary result before publishing it without replacing an existing observation. After an interrupted save the next poll retries missing trailing sessions. If a later record already exists beyond a gap, or recorded observation times move backwards, the tracker stops scoring pending archive review. Preserve the original daily files when moving hosts. Recovery cannot make a late prediction timely.

### December 18 earnings coverage audit

Run `python -m analysis.wgo_revision` with the SEC contact configured. This one-day research scan reconciles SEC full-text search with the [daily master index](https://www.sec.gov/Archives/edgar/daily-index/2026/QTR4/master.20261218.idx). The 239 regular 8-K rows represent 234 accessions, with joint filers grouped by accession. Twelve identified item 2.02. The scan read 15 EX-99 exhibits and found no explicit revision using the existing verb rules. It leaves the 22-company prospective cohort untouched.

Comparing Winnebago's [October release](https://www.sec.gov/Archives/edgar/data/107687/0001628280-26-066605.txt) and [December release](https://www.sec.gov/Archives/edgar/data/107687/0001628280-26-080245.txt) by fiscal period and units recovered a revision described as an update. Midpoints fell from $2.725 billion to $2.625 billion in revenue, $1.20 to $0.85 in reported diluted EPS and $1.95 to $1.70 in adjusted diluted EPS. This parser covers the two Winnebago formats only. December 18 Alpaca adjusted prices showed WGO opening 7.44% below the previous close and closing down 6.00%. SPY closed up 1.48%. The weekend observation cannot claim any Friday return. No signal or order was added.

### December 21 to 28 earnings revision comparison

Run `python -m analysis.revision_pair` to score a fixed five-session comparison. The local research launcher checks every 15 minutes. The registration records four SEC document hashes and the broker calendar.

Darden raised the low end of its fiscal 2027 continuing-operations diluted EPS range from $11.10 to $11.20 and kept the high end at $11.35 ([September](https://www.sec.gov/Archives/edgar/data/940944/0000940944-26-000032.txt), [December](https://www.sec.gov/Archives/edgar/data/940944/0000940944-26-000079.txt)). Winnebago lowered its reported EPS range. Carnival's September and December annual outlooks covered different years, so no revision was inferred.

The hypothesis is that DRI beats WGO, SPY and XLY from the first adjusted open through the fifth close. Apply 10 bp per fill to each, then 50 bp to DRI alone. Require all three stressed differences to be positive. The stocks are in different industries and the releases were selected after Friday's moves. This one comparison excludes Friday and cannot establish a general effect. No orders or short positions.


### Filing comparison quote screen

Run `python -m analysis.owner_quotes --prior-week` to inspect December 14 through 18 at 09:35 Eastern. The updated tracker checks DRI against WGO, XLY and SPY alongside the two ownership studies. The DRI spreads ranged from 44.25 to 134.31 bp and WGO from 162.53 to 401.91 bp. Both exceeded 15 bp on all five samples. One sample per day cannot establish conditions throughout the window.

The dashboard hides the raw ask-to-bid comparison for a group if any required leg fails. The adjusted daily bar tests remain unchanged. The v2 quote archive keeps these checks separate from the earlier rehearsal.

### Minute-by-minute opening liquidity

Run `python -m analysis.filing_window` to check the latest SIP quote before each minute from 09:35 through 09:44 Eastern on December 14 to 18. The same 15-second age, 5-second alignment to SPY and 15 bp spread checks apply. Require every leg to pass at the same sample. No rule changes or orders.

| Date | First DAL, JETS and SPY pass | Passing samples | DAL ask change less SPY ask change since 09:35 |
| --- | --- | ---: | ---: |
| Dec 14 | 09:36 | 7 | -3.79 bp |
| Dec 15 | 09:39 | 3 | -22.34 bp |
| Dec 16 | 09:37 | 6 | +20.18 bp |
| Dec 17 | 09:36 | 7 | -18.87 bp |
| Dec 18 | 09:35 | 10 | 0.00 bp |

The first eligible sample captured all five days versus one at 09:35 alone. The reference asks are descriptive and may fail the screen. DRI passed individually twice, WGO, CLNE and FMAO never passed, and neither of those groups had a qualifying minute. These are pre-study liquidity observations from delayed data, with no evidence of achievable fills or predictive returns. Keep the December 21 fixed-time comparison separate.

### Delta delayed confirmation

The separate December 21 to 28 study is registered in `analysis/dal_window_registration.json`. Run `python -m analysis.dal_window --watch` for periodic checks or `--rehearse` to repeat the first five historical entry checks. The local launcher includes the watcher. Results are under `research_runs/dal-window-v1/study`. No orders.

Use the first jointly eligible minute between 09:35 and 09:44 Eastern inclusive. Five seconds later require new DAL, SPY and JETS quotes after that minute, still meeting the 15 bp spread, 15-second age and five-second alignment to SPY limits. No retry after failed confirmation. Use these asks and December 28 bids five minutes before close. An invalid exit leaves the comparison unscored. DAL must exceed both benchmarks after 50 bp per DAL fill and 10 bp per benchmark fill. Also report 10 bp on all legs.

All five December 14 to 18 rehearsals met the confirmation condition. This is a delayed SIP replay of a prespecified rule. Raw prices omit distributions, depth and actual order latency. The prior week informed the rule and is excluded from prospective results. The original fixed-time comparison remains separate.

### Delta ownership reconciliation

Run `python -m analysis.dal_history` with an SEC contact configured. The November 16 Schedule 13G/A reported 64,450,000 shares as of September 30. The December 18 Form 3 and Form 4 were accepted at 20:48:39 and 20:54:04 Eastern. Acceptance times do not establish first public availability. Use the reporting group position once and do not sum related owners.

The Form 3 balance of 65,791,238 exceeds the prior snapshot by 1,341,238 shares. These documents do not assign the intervening change to the six Form 4 purchases. Those rows add 740,290 shares on December 16, 665,654 on December 17 and 2,409,818 on December 18. Each running balance reconciles through 69,607,000 shares. Reported weighted prices imply about $308.42 million in purchases. Interpret the signal as an addition to an existing holding. The registered test and execution rules are unchanged.

### Delta before disclosure

Run `python -m analysis.dal_context`. From December 15 close to December 18 close, adjusted SIP returns were DAL +1.593%, SPY +5.983%, JETS +0.036% and an equal initial investment in UAL, AAL, LUV and ALK -1.168%. The Form 4 purchases amounted to 11.54%, 10.43% and 17.97% of reported raw DAL daily volume on December 16, 17 and 18 respectively. Those ratios do not establish execution venues or price impact.

As an exploratory baseline, select the earliest three-session close-to-close period when DAL beat both airline comparisons but trailed SPY. Measure from next open through the fifth close, then allow another signal at that close. Exclude the three December purchase dates from historical outcomes. The 2016 onward sample had 187 non-overlapping holdings. At 10 bp per fill DAL beat SPY and JETS together 71 times (38.0%), versus 198 of 550 (36.0%) for an unconditional five-session schedule. Median excess was -0.275 percentage points versus SPY, +0.242 versus JETS and +0.136 versus the four peers. Charging DAL 50 bp per fill reduced joint wins to 48 of 187. The peer list was chosen retrospectively and the two samples overlap. These are price patterns without a requirement for an ownership filing. They cannot estimate the effect of Berkshire purchases or support changing the registered forecast.

## December 20 update | Berkshire purchase disclosures

Run `python -m analysis.berkshire_returns` with the project installed and SEC and Alpaca SIP access configured. The study fingerprints the reviewed filings and uses locally cached adjusted daily prices.

Of 56 original Form 4 filings in the [Berkshire SEC index](https://data.sec.gov/submissions/CIK0001067983.json) from January 2025 through December 18, 2026, ten showed qualifying common share purchases without sales. Two Lennar disclosures overlapped prior holdings and Delta was pending. The four reviewed Lennar purchases included both classes, modeled at equal weights.

Enter at the first open after both filing day and New York acceptance day. Exit at the fifth session close. Compare each event with SPY over identical dates, charging SPY 10 basis points per side. The delay shifts both endpoints by one session for the same seven events.

| Entry | Stock cost per side | Beat SPY | Mean gap (pp) | Median gap (pp) |
| --- | ---: | ---: | ---: | ---: |
| First open | 10 bp | 5/7 | +0.724 | +2.354 |
| First open | 50 bp | 5/7 | -0.078 | +1.560 |
| One session later | 10 bp | 4/7 | +0.345 | +1.137 |
| One session later | 50 bp | 4/7 | -0.453 | +0.353 |

These are event averages across four issuers. Repeated issuers, retrospective selection and assumed fills limit inference. The cost and delay checks are exploratory. No market impact model or portfolio compounding is included. Keep the separate Delta forward observation unchanged.

### Does prior momentum explain the result?

Run `python -m analysis.berkshire_controls`. Each filing gets ten historical comparisons for the same stock or class basket. Rank proxy filing days in the preceding 252 sessions by distance in five-session performance relative to SPY, ending the day before disclosure. Use the closest nonoverlapping five-session holding periods ending before the momentum window. Charge both sides 10 bp per fill. Earlier filings may appear in these comparisons and matches may be distant during extreme moves.

| Prior performance | Events | Mean gap vs SPY (pp) | Mean gap above matched history (pp) |
| --- | ---: | ---: | ---: |
| Ahead of SPY | 5 | +1.364 | +2.340 |
| At or below SPY | 2 | -0.877 | +0.685 |
| All | 7 | +0.724 | +1.867 |

Five events exceeded their matched mean. Removing one issuer at a time left the average gap vs SPY between +0.174 pp (excluding SIRI) and +1.685 pp (excluding LEN). The comparison cannot isolate the effect of a disclosure. Controls share market history and do not match on volatility or news.

Delta trailed SPY by 2.286 pp before December 18. Its ten historical comparisons averaged -0.686 pp vs SPY. This is descriptive context only. Delta has no outcome in this sample and the two earlier laggards provide too little evidence to change the forward protocol.

### Selective local collection

For a smaller set of background jobs, run the following in PowerShell with the project interpreter path in `$python`.

```powershell
./scripts/start-research-watchers.ps1 -PythonExecutable $python -Only official,attention,form4,dal-window,dal-owner,headline-quote
```

Add `-InspectOnly` to check process presence. Inspect the corresponding logs for successful data retrieval. Omitting `-Only` retains the full startup list. Selection leaves other running collectors untouched.

### Chip export coverage

Run `python -m analysis.chip_policy --watch` for half-hourly Google News RSS snapshots. The separate research screen flags NVDA, AMD or INTC for review when two publisher labels remain after exact headline deduplication within six hours. It excludes future timestamps, missing dates and question headlines. Publisher labels can include syndication. The counts measure coverage, with no direction, policy verification or orders implied. For prospective evaluation use the first local observation time of a flag, never the earlier article timestamp. Repeated polls of a story are not independent observations.

### Nvidia downside forecast baseline

Run `python -m analysis.chip_baseline` with Alpaca SIP access. The adjusted daily series runs from January 3, 2017 through December 21, 2026, before the alert. Using the forward scorer with 10 bp costs per side, NVDA trailed both SOXX and SPY in 185 of 501 disjoint five-session windows (36.93%). Moving the endpoint back one to four sessions yielded 33.40% to 35.80%. These schedules share data and should not be pooled.

The latest 50 windows had 18 joint losses. An exploratory comparison also found 18 in 50 after matching the prior five-session return vector across the three instruments by squared distance. The match skips the proxy alert day before measuring five subsequent sessions. Greedy selection keeps all eleven sessions disjoint and excludes the current five-session input from historical examples. Matches are approximate. Median prior SOXX performance was +7.91% versus +13.08% in the alert setup.

These comparisons do not condition on actual export coverage and cannot establish its predictive value. The December 23–30 forecast remains unchanged. A single successful forecast would still be consistent with ordinary price variation.

### Historical single-publisher export headlines

Run `python -m analysis.chip_news_history` with the same adjusted price cache and Alpaca news access. The January 2025 through December 21, 2026 query returned 750 NVDA articles, all from fiscal.ai, beginning April 29, 2026. Coverage before that date is unknown. Eight headlines matched the policy classifier. No cross-publisher confirmation is possible in this sample.

For this exploratory proxy, use the first session after the later creation or update date in New York. Measure five sessions with the registered scorer and ignore further events through the fifth close. Three articles overlapped and one window was pending at the cutoff. NVDA lagged both benchmarks in one of four completed windows. Median gaps were -1.13 percentage points against SOXX and +1.145 against SPY. Historical timestamps cannot verify actual receipt time. This tiny sample mixes different policy events and provides no basis to trade the alert.

### December opening quote availability

Run `python -m analysis.dbc_seconds --original-sip` with Alpaca SIP access. Across December 14–22, 2026, sample each second from 09:35 through 09:44:59 New York time. Use the last quote strictly before each sample for DBC and SPY. Require positive prices and sizes, uncrossed quotes, age at most 15 seconds, spreads at most 15 basis points and timestamps within 10 seconds of each other.

Of 4,200 samples, 4,198 passed. DBC lacked a timely quote at the first sample on December 21 and exceeded the spread limit at the first sample on December 22. For each session, every integer starting offset within a fixed 60, 87 or 159 second polling interval encountered at least one passing sample. The latter intervals approximate the median and maximum gaps in a nine-check worker snapshot taken outside the entry window.

This paired quote diagnostic assumes continuous uptime. It does not replay network delays, broker checks, actual strategy selections or orders. Samples share quotes and are not independent. There is no evidence in these windows that widening spreads or shortening the polling interval would recover an otherwise missed session.

### Momentum lookback disagreement

Run `python -m analysis.momentum_neighbors` with Alpaca SIP access. At the December 21, 2026 close, 126-session momentum selected DBC (+8.13%). Both 105 and 147 sessions selected cash. Only two earlier entry dates in the January 2017 onward history had a positive middle choice surrounded by cash, December 14 and 21, 2026. Neither has 21 sessions of follow-up.

The replay compares the original rule, switching a positive choice to SPY when neither neighbor agrees, moving to cash only when both neighbors select cash, and holding SPY. Each portfolio starts at one dollar, enters at the following adjusted open, reviews every 21 sessions and liquidates at the last close. Cash earns zero. The simulation excludes intraday stops and live quote gates.

Across 21 staggered starts in 2018 through December 21, 2026 with 10 bp per fill, median terminal values in that order were 1.902, 1.805, 1.902 and 2.981. For starts in 2022 they were 2.239, 2.155, 2.239 and 1.697. These overlapping periods show start-date dependence. The cash variant was explored after seeing the current disagreement. Neither incomplete episode establishes a reason to override the registered rule.

### Starting price sensitivity

Run `python -m analysis.momentum_anchor` with the neighboring momentum dataset. Across all 43 lookbacks from 105 to 147 sessions at December 21, DBC won 28, cash 14 and SPY one. DBC gained 8.13% from the June 23 adjusted close but only 2.45% relative to the median starting close. These lookbacks share prices.

The output columns show cumulative percentage returns for original rotation, rotation on median momentum, SPY switching to DBC on a strict majority, and SPY alone. The last alternative was developed after inspecting the disagreement. Entries use next opens, fixed 21-session reviews and a final close. Calendar year comparisons restart each book separately and 2026 ends December 21.

Across 21 overlapping 2018 starts at 10 bp per fill, median returns through the cutoff were 90.20%, 74.84%, 203.72% and 198.06%. The switch beat paired SPY in only 11 starts, falling to three at 50 bp. It beat SPY across every 2022 start but lost across every 2021 start. A higher median in one cost scenario is insufficient for promotion.

### Majority switch attribution

Run `python -m analysis.commodity_attribution`. Daily adjusted closing values reconcile to the original replay for all 21 schedules at both fee levels. The first valuation includes entry costs and the last includes liquidation. Compare each strategy to SPY on identical dates before taking the median. At 10 bp per fill the median ratio of final wealth to SPY minus one was +0.83%. This differs from comparing two separately calculated medians.

Omitting 2022 return factors left zero winning schedules and median relative wealth of -24.32% at 10 bp or -32.09% at 50 bp. Omitting 2026 through December 21 instead left all 21 ahead at 10 bp. These are attribution calculations preserving the original decisions, including signals based on prices in omitted years. Median maximum drawdown measured at daily closes was 33.80% for both portfolios. No schedule reduced maximum drawdown. Keep this variation research-only.

### Hourly event assessment audit

Run `python -m analysis.event_sessions` against the local research ledger with Alpaca calendar access. The December 22 morning snapshot contained 11,010 traced hourly assessments and zero directional calls. Of 4,712 regular-session assessments across 3,016 events, 2,351 had freshness as their recorded rejection stage and 2,289 had importance. All seven market-data rejections occurred outside regular hours. These are recorded stages, not independent causes. An event can be reassessed and appear in both session groups. The audit classifies the thesis creation timestamp, separately counting first receipt during regular trading.

No directional calls means no realized accuracy estimate for this engine. The separately registered ETF trial has its own execution checks.

### Execution feed correction

The earlier seven-session audit used consolidated SIP history. The local paper worker uses IEX for execution quotes. Run `python -m analysis.dbc_seconds` to use the configured execution feed. Separate cache paths prevent mixing IEX and SIP responses.

For December 14–22, IEX passed 4,098 of 4,200 one-second paired samples versus 4,198 on SIP. Including December 23, IEX passed 4,691 of 4,800. The 109 failures comprised 51 stale or missing DBC quotes, 46 excessive timestamp differences, nine wide DBC spreads and three wide SPY spreads. Each tested 60, 87 and 159 second polling schedule found eligible quotes on every date at every integer starting offset. Availability in historical data does not establish an actual order, fill or live API response.

### December 24 semiconductor attention test

The December 23 sector search returned 100 headlines. The screen counted 24 distinct recent titles across 22 outlet labels. Coverage can reflect repeated reporting on one debate. Neither a new law nor independent confirmation is inferred.

The frozen forecast in analysis/sector_event_dec24.json requires the absolute difference between SOXX and SPY open-to-close percentage returns to exceed 1.4004872864685047 percentage points. The comparison uses the median of 20 completed sessions ending December 22. December 24 is a short session, so the exposure time differs from most baseline days. This tests attention only. It makes no direction or profitability claim and submits no orders.

Run python -m analysis.sector_event on the original PC after 13:16 Eastern on December 24 to verify the archives and score the outcome. The optional --watch process checks every 15 minutes until successful. Its local research_runs/chip-sector-v1 directory holds the original public feed snapshot and the adjusted price data.

### Semiconductor session-length comparison

Run python -m analysis.sector_hours to reproduce historical context from the adjusted panel and broker calendar. All 2,756 dates matched. After excluding 21 warm-up sessions, the fixed December forecast threshold was exceeded on 467 of 2,713 full sessions and 2 of 22 shortened sessions. Both shortened sessions were July 3 dates in 2017 and 2018. The median absolute gap was 0.6228 percentage points for full days and 0.4822 for short days.

For a comparison using only historical information, calculate a separate median for each day using 20 sessions ending two sessions earlier. The gap beat that moving threshold on 1,354 full days and six shortened days. None of the five December 24 sessions cleared either threshold. These samples include days without policy news and do not estimate its causal effect. The original forecast remains fixed.

### December momentum entry price replay

The 126-session rule selected DBC for each December 10–23 morning using prior closes. The ten historical windows all had an eligible IEX pair on the first five-second recheck or one second later. All ten matched consolidated SIP asks within the time and spread checks. This assumes checks every second. Worker timing, actual orders and fills can differ.

For each morning subtract SPY's opening-price-to-IEX-ask change from DBC's. The median absolute difference was 23.25 basis points, ranging in signed terms from −47.73 to +40.24. The same comparison using simultaneous SIP asks instead of opening prices had a median absolute difference of 0.49 basis points. Timing mattered more in this sample than feed choice. Neither measure is a broker fill cost. Keep the fixed paper gates and avoid using opening prints as proxy fills.

Run python -m analysis.momentum_entry with each of research_runs/opening-quotes-44372c11a59718ec.json and research_runs/opening-quotes-57645d9938d12e3a.json on the research PC. The original captures decoded UTF-8 punctuation as Windows-1252. The replay verifies the original digest and checks that only the limitations text differs from the current plan.

### DBC holding periods through December 23

Run python -m analysis.momentum_hold on the research PC with the two opening quote captures above and the December 23 action snapshot under research_runs/momentum-entry-match/actions-dec23.json. The snapshot was copied from the opening comparison archive before its next refresh. The replay buys at the first passing IEX recheck ask and marks at the later recheck bid. It models 0.10% per side and accrues reported ordinary distributions without reinvestment only when entry precedes the ex-date and exit is on or after it. The recorded rates were $2.336525 for SPY on December 18 and $0.86433 for DBC on December 21.

Across nine starts from December 10 through December 22 with a common December 23 exit, DBC trailed SPY every time. The median gap was −2.192 percentage points. With each start instead ending the next trading morning, DBC led three times and the median gap was −0.707 points. The common-exit observations overlap and the adjacent intervals share quote boundaries. These short retrospective windows describe recent relative weakness. They neither reproduce the scheduled 21-session rotation nor show paper fills.

### Relative weakness in the momentum leader

Run python -m analysis.relative_fade to test switching an otherwise eligible non-SPY leader into SPY when its adjusted close ratio to SPY fell over ten sessions and declined on more than five of those sessions. Decide at the close, change holdings at the next open and rotate every 21 sessions. Only complete blocks count. This is exploratory research motivated by December observations. The historical panel ends October 30, 2026.

At 0.10% per side, the median cumulative change against the unchanged rule across 21 overlapping start offsets was +29.33 percentage points in 2017–2023 but −4.93 points from 2024 onward. The full-period filtered strategy lagged SPY by 56.16 points. At 0.30% per side it lagged SPY by 131.91 points.

A separate event test takes the first qualifying close and waits 21 sessions before considering another signal. The leader beat SPY in 34 of 68 nonoverlapping holds, with median excess of +0.036 points. It led in 12 of 17 recent holds and 11 of 18 DBC holds. DBC observations are a subset of the pooled sequence. These counts do not show a reliable reversal. The December 22 close had five declining relative sessions, so the strict majority test did not fire. Keep the original paper rule.

### Nvidia after the first close

The December 23 NVDA close led SOXX by 2.011 percentage points and SPY by 4.334 points in the registered simulation. This prompted a retrospective check using the unrounded leads and prior adjusted history from January 2017 through December 21, 2026. This analysis uses the observed first day and cannot independently validate the original policy signal.

Run python -m analysis.chip_reversal on the research PC. The original five-day schedule had seven first days at least as strong against both funds. One ended behind both. Across five overlapping schedules the comparable counts ranged from six to thirteen per schedule. For a separate count, scan every start in chronological order and skip the next four starts after each qualifying close. Of 42 nonoverlapping periods, six ended behind both funds by day five. Two of seven since 2024 did so.

Buying at the next open excludes the initial jump and the subsequent overnight move. Nvidia beat both funds in 19 of 42 such four-session holds, with median excess of +0.078 points vs SOXX and −0.530 points vs SPY. Each fund incurs 0.10% per side. These price comparisons include unrelated news environments. The original five-session downside forecast remains unchanged and no order follows from this check.

### December 23 momentum rank stress test

Run python -m analysis.momentum_paths on the research PC. The verified December 23 snapshot ranks DBC first at +8.84% over 126 sessions, ahead of SPY at +0.59%. DBC gained 23.23% over the first 63 sessions and lost 11.68% over the second 63. With all eight prices held flat the first change of leader occurs after 17 sessions as old returns leave the window.

Append each historical sequence of 21 joint close-to-close returns to the same December 23 history and recompute the rolling rank daily. In 129 nonoverlapping sequences counted backward from October 30, 2026, DBC ranked first in 129 at day five, 118 at day ten, 67 at day fifteen and 54 at day 21. Only 14 sequences retained DBC throughout. QQQ finished first in 41. Across the 21 overlapping start schedules DBC finished first in 35.7% to 46.5% of scenarios.

This is a sensitivity test conditional on the current lookback. Historical paths are not probability forecasts. Ranking first is distinct from a profitable trade. The paper study keeps its original 21-session rotation.

### Two-close rank exit

Keep the scheduled 21-session rotation. Switching to SPY after a holding
lost first place for two consecutive closes helped in the recent sample
at low costs, but the improvement reversed at higher costs. The older
archive also shows substantial losses relative to scheduled rotation.

Run `python -m analysis.rank_exit` with the cached early-cycle and
breadth/credit panels. Decisions use the prior close and execute at the
next adjusted open. Stay in SPY until rebalance after an exit. Charge each
purchase and sale, including liquidation at the last close. Each row gives
median paired differences in cumulative return (percentage points) over
21 overlapping rebalance offsets, using complete blocks only. Wins count
offsets beating scheduled rotation. These are simulations, not independent
trials or broker fills.

| Period | Cost per side | vs rotation | vs SPY | Extra trades | Wins |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2007–16 | 10 bp | -54.95 | -12.38 | 144 | 1 |
| 2007–16 | 30 bp | -84.64 | -79.86 | 144 | 0 |
| 2017–23 | 10 bp | +8.73 | -66.42 | 80 | 15 |
| 2017–23 | 30 bp | -11.86 | -107.26 | 80 | 2 |
| 2024–Oct 2026 | 10 bp | +6.16 | +17.23 | 32 | 13 |
| 2024–Oct 2026 | 30 bp | -5.69 | -1.24 | 32 | 7 |
| 2017–Oct 2026 | 10 bp | +18.16 | -91.47 | 112 | 14 |
| 2017–Oct 2026 | 30 bp | -37.39 | -188.49 | 112 | 3 |

### GLNG quote timing before the December 24 ownership comparison

Using the five December 17–23 sessions, all five closing samples passed.
At 09:35 Eastern, two GLNG quotes were missing and the other spreads were
34.3, 36.1 and 78.2 basis points, above the 15 bp cap. At a fixed 10:00
Eastern, two quotes were missing and one was over five seconds out of
sync with SPY. Two usable sessions fall short of the three required.

Run `python -m analysis.glng_timing` with the local December 24 screen
archive and SIP access. The median sum of entry and exit half-spreads
for the two usable delayed pairs was 8.42 bp. This omits missed entries,
slippage and market impact. It cannot validate costs at the opening
auction. Leave the registered five-session comparison and paper rules
unchanged.

### DBC and SPY on early closes

Run `python -m analysis.short_session` for all nine 13:00 Eastern closes
from January 2023 through December 23, 2026 and their preceding full sessions.
Both consolidated quotes passed at 09:35 on all 18 mornings. Median DBC
spreads were 4.475 bp on early closes and 4.497 bp on full sessions.

Separately, replay IEX quotes each second from 09:35 through 09:44:59.
Require both symbols to pass the trial age and spread checks at the sample
and five seconds later. Of 595 possible starts per morning the median
passing count was 572 on early closes (minimum 501) and 565 on full days
(minimum 491). The overlapping samples measure quote availability only.
They cannot establish fill rates, profitability or a reliable holiday
effect. Keep the existing entry limits.

### Position changes in Form 4 purchases

For a single non-derivative purchase with explicit direct or indirect
ownership, subtract shares purchased from the reported ending balance.
Measure the purchase as a percentage of that prior balance. Leave the
percentage blank for zero prior shares, ambiguous balances, footnoted
balances or multiple transaction rows. This describes one ownership line.
It does not measure personal wealth or establish independent decisions.

In the December 23 GLNG filings, the [CEO](https://www.sec.gov/Archives/edgar/data/1207179/000211734226000004/0002117342-26-000004-index.htm)
reported 15,000 shares purchased directly, increasing the balance from
32,000 to 47,000 (+46.88%). A [director](https://www.sec.gov/Archives/edgar/data/1207179/000170963026000007/0001709630-26-000007-index.htm)
reported 100,000 shares purchased through Drew Holdings Limited, increasing
that balance from 3,050,000 to 3,150,000 (+3.28%). This supplemental review
followed registration. It changes neither the comparison nor trading rules.
Existing archived decisions remain unchanged.

### Does a larger proportional purchase predict higher returns?

Keep holding changes descriptive. Run `python -m analysis.holding_size`
against the original insider event study and its 15 SEC archives.
This exploratory split reuses known outcomes. The original historical
holdout is no longer independent for this question. Only single direct
purchase rows with an unambiguous prior balance enter the size comparison.
New positions and unknown quantities are reported separately by the script.

Mean 20-session excess over gross SPY in percentage points, starting at
the next session open and charging the stock 10 bp per side. Counts show
priced events over eligible events within each group.

| Filing dates | Increase at least 25% | Smaller increase |
| --- | ---: | ---: |
| 2023 | -3.85 (6/6) | -4.92 (7/7) |
| 2024 through September 2026 | -3.30 (15/16) | -1.81 (34/36) |

In the later sample, equal issuer weights gave -3.29 and -2.10 pp.
Charging 30 bp per side gave event means of -3.69 and -2.21 pp.
Treating missing stock prices as a full loss at baseline costs gave
-9.34 and -7.39 pp. Ninety of 168 events lacked an unambiguous size
classification and 13 represented new positions. Small groups and
overlapping windows limit inference. No paper rules changed.

### Insider purchases after relative strength

Run `python -m analysis.insider_strength` against the archived insider
study. Require 21 consecutive closes strictly before the filing date.
A leader beat SPY over those 20 intervals. Use the existing next-session
open through the twentieth close, charging stock costs against gross SPY.
This exploratory reuse of the historical sample is not a fresh validation.

| Filing period | Leaders vs SPY at 10 bp per side | Other stocks vs SPY | Leaders at 30 bp |
| --- | ---: | ---: | ---: |
| 2023 | +0.76 pp (18) | -0.22 pp (22) | +0.35 pp |
| 2024 through September 2026 | -1.83 pp (31) | -0.87 pp (75) | -2.23 pp |

The original 168 events include 22 without complete prior history.
The later leader median was -2.51 pp and equal issuer weighting gave
-2.09 pp at 10 bp. Keep this combination out of the buy rules.

For each leader, compare excess return with the same stock's average
excess return in earlier nonoverlapping 20-session holding periods that
also followed relative strength. Skip a session between each control
signal and entry. End controls before the event lookback. At 10 bp,
12 of 17 matched 2023 events beat their controls (mean difference
+5.61 pp), falling to 15 of 31 later events (-0.19 pp). Controls may
contain other filings and differ in market conditions. Overlapping
events and reused stocks limit inference about the effect of disclosure.

### How much retry time survives a late start?

Run `python -m analysis.late_start` after caching the short-session quotes.
The timing file contains the first 30 adjacent pairs of trial checks from
the December 23 worker log (21:06–21:53 UTC). For each pair, measure both
delays from the first ingestion start. Round up to the next second and
require valid DBC and SPY IEX quotes then and five seconds later, entirely
inside the 09:35–09:45 Eastern grid. Cross these timings with nine early
close mornings. Counts below are out of 270 overlapping scenarios.

| Ingestion starts (Eastern) | First usable | Either usable | Both usable |
| --- | ---: | ---: | ---: |
| 09:35 | 250 | 259 | 216 |
| 09:40 | 255 | 270 | 243 |
| 09:43 | 263 | 263 | 65 |
| 09:44 | 204 | 204 | 0 |

Keep the worker available before the window. These after-hours intervals
include regular polling delays. The opening loop can shorten waits.
Boot, sign-in, connection recovery, extra broker delays, risk checks
and order fills are outside this replay. The counts do not estimate
execution probabilities or establish an optimal start time.

### Excluding the most recent month from momentum

Run `python -m analysis.skip_month` with the cached early and recent
panels. Add `--latest` after the close to verify the current selection
against the matching local preflight and fresh SIP prices.

Both variants start 126 sessions before the decision close. The alternative
ends 21 sessions early. Each selects the strongest positive return or cash
and trades at the next adjusted open every 21 sessions. Use complete blocks
and charge each fill, including liquidation. Figures are median paired
cumulative return differences in percentage points across 21 overlapping
start offsets. These are simulated returns.

| Period | Skip vs original, 10 bp | Skip vs original, 30 bp | Skip vs SPY, 10 bp | Skip vs SPY, 30 bp |
| --- | ---: | ---: | ---: | ---: |
| 2007–16 | -30.99 | -29.62 | +9.22 | -22.94 |
| 2017–23 | -14.74 | -12.57 | -88.70 | -103.39 |
| 2024–October 2026 | -14.54 | -14.29 | +2.85 | -2.33 |

On December 23, 2026 both rules selected DBC. Over the last 21 sessions
DBC gained 0.67% versus 2.01% for SPY. The earlier 105 sessions accounted
for most of DBC's 8.84% full-period gain. Retain the original trial rule.

### Positive DBC month behind SPY

Run `python -m analysis.dbc_relative` with both cached panels. This
exploratory rule arose from the December 23 selection. Require DBC to
win the original 126-session ranking while gaining less than SPY over
the last 21 sessions and still gaining in absolute terms. Starting at
the first qualifying next open, hold for 21 open-to-open intervals
and skip overlapping starts. Both assets pay 10 bp per side.

| Entry period | DBC wins | Median vs SPY | Mean vs SPY | Worst vs SPY |
| --- | ---: | ---: | ---: | ---: |
| 2007–2016 | 6/6 | +1.78 pp | +2.87 pp | +0.05 pp |
| 2017–October 2026 | 8/14 | +0.64 pp | -0.39 pp | -12.05 pp |

The later mean was -1.44 pp without the best observation and +0.51 pp
without the worst. Charging DBC 30 bp while keeping SPY at 10 bp left
7 wins in 14 later windows. These small samples cluster in a few years.

Separately, substitute SPY on qualifying scheduled rebalances and
compare cumulative net returns over all 21 overlapping start offsets.
With 10 bp per fill on both strategies, the median change was -6.76 pp
in the earlier period and +2.05 pp in the later one. At 30 bp these
changes were -7.29 and -3.39 pp. Retain the original paper rule.

### December 23 distribution reconciliation

Run `python -m analysis.distribution_rank` with the local SIP and corporate
action cache or a configured Alpaca connection. Compare the eight funds
over 126 sessions from the June 25 close through the December 23 close,
2026. The cash method adds gross non-special cash amounts with ex-dates
strictly after the starting close through the ending date to the final
raw price. It assumes one share without reinvestment. The provider labels
the December DBC distribution as return of capital.

| Historical input | DBC | SPY | Leader |
| --- | ---: | ---: | --- |
| Raw closes | 5.607% | 0.019% | DBC |
| Raw closes plus cash | 8.817% | 0.594% | DBC |
| Provider-adjusted closes | 8.840% | 0.594% | DBC |

This is a historical sensitivity check using one provider. It does not
forecast returns. The December 21 DBC and December 18 SPY ex-dates precede
the proposed December 24 entry. The supplemental estimate excludes both
payouts for new shares even though payment occurs later. No ledger or
order settings change.

### Timing of reported executive praise

The public official monitor separately displays attributed executive
praise from secondary headlines. It does not treat these stories as
verified statements, ownership changes or stock endorsements. The
registered classifier is unchanged.

Run `python -m analysis.praise_delay` with the local news archive and SIP
access. A December 17, 2026 NVDA headline arrived 266.1 minutes after its
publication timestamp. Compare the first allowed time after each timestamp,
using a 15-minute delay and a 09:35 Eastern floor, with a common exit five
seconds before close. Charge 10 bp per side on both assets in addition
to crossing the quoted spread.

| Starting information | Entry Eastern | NVDA | SPY | Difference |
| --- | --- | ---: | ---: | ---: |
| Publication timestamp only | 09:35:00 | +4.327% | +1.492% | +2.835 pp |
| Local receipt | 11:45:29 | +1.210% | +0.207% | +1.003 pp |

The earlier entry was unavailable to the collector. Both are retrospective
quote simulations. One selected headline offers no evidence of causality
or repeatable returns. No order was placed.

The local December 17 wake record overlaps 260.4 minutes of the 266.1
minutes between publication and receipt. The first subsequent recorded
endorsement search began about 5.5 minutes after wake. The overlap
cannot establish when the headline first became available from the
news service. Retain the actual receipt time in every simulation of
local availability. The dashboard reports the union of clipped sleep
intervals and the previous completed endorsement search separately.
These local power records describe only the PC displaying the dashboard.

### Official purchase headline availability

At the December 23 review, 17 matching headlines arrived in three
batches of four, eight and five. All were over the six-hour limit.
None had a recorded successful targeted purchase search between
publication and receipt. All deadlines overlapped recorded sleep,
Modern Standby or a forward clock adjustment on the collector PC.
The dashboard merges overlapping intervals before counting minutes.
Missing host history is reported as unavailable.

This measures local observation gaps. The archive cannot tell whether
continuous polling would have found those headlines sooner. These are
unverified secondary reports. Keep the receipt timestamps and the
registered deadline unchanged. No retrospective entries are eligible.
