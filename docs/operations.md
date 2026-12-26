# Operational reference

Start with [getting-started.md](getting-started.md) for a fresh installation. This reference includes development-era phase names and maintainer-specific local service details. Local run artifacts and account observations are not part of the public checkout.

## Local dashboard

Open `http://127.0.0.1:8501` on this computer. The **Paper trial** workspace is the
default view: it reads the ledger every 15 seconds and shows the selected asset,
verified service/cycle status, next entry window in Winnipeg time, separate allocation
values, positions, fills, and comparison chart. Unfilled or not-yet-valued positions
do not produce a performance claim. Its stop form requires confirmation and records
a local request; the running worker handles cancellation and liquidation.

Start or locate the local dashboard with `scripts/start-dashboard.ps1`. The helper
binds loopback only, records its process and logs in `logs/dashboard-session.json`,
and refuses to replace an unrelated process on the requested port. Pass
`-PythonExecutable` and `-Port` for another local environment or unused port.

The existing local services use the original finance-ai-dashboard environment
with Streamlit 1.62 and Pillow 12.3. The review environment is separate.
Its tested Windows Python 3.12 dependency set is in `ui_checks/requirements-tested.txt`.
The Windows CI job installs the same set alongside the project using
`python -m pip install -r ui_checks/requirements-tested.txt -e .` in a clean environment.
Linux resolves project dependencies separately for the proposed host.
Use Streamlit 1.68 and Pillow 13 together for the reviewed setup. Check
`python -m pip check` before switching services. Installing a new environment
does not upgrade an already running worker. Avoid starting duplicate paper workers.

UI checks run with `python ui_checks/test_trial_ui.py` from this directory in a working
Streamlit environment. They use a temporary database and forbid Alpaca requests,
including during stop-control tests. Backend checks remain under `tests/`.

`scripts/restart-paper-service.ps1` is a controlled local upgrade helper: it requires
a verified closed market, zero positions/open orders, and an integrity-checked backup;
it checks the saved process identity and refuses duplicate workers. This helper is
not an automatic startup service or a general recovery mechanism for an open account.

## Prospective momentum paper trial

`trial-preview` computes the frozen 126-session momentum target from prior-session
SIP closes and sends no order. `trial-arm` creates the bounded trial only when global
paper execution and broker reconciliation are healthy. `trial-status` reports its
separate virtual books and saves a readable status under
`research_runs/momentum-forward-paper-v1`. `trial-stop` requests cancellation of
pending buys and liquidation of owned quantities at an eligible open-market cycle.

This is a new exploratory forward experiment, not a reversal of the historical
rejection in `etf-regime-research-v1`. It allocates $100 virtual cash to the fixed
momentum rule and $100 to a real paper SPY control, charges an extra modeled 10 bps
per fill, and journals broker fills, partial/canceled quantities, signal evidence,
reservations, and valuations. Both allocations live in the same Alpaca paper account;
they are not separate accounts or an account reset. Quotes drive price-only marks:
Alpaca does not simulate dividends, so economic total return remains unverified.

The rule checks its target every 21 sessions. Entries and rotations are allowed only
5–15 minutes after the regular open, with quote freshness/spread checks and paper
risk limits. The strategy stops at a $25 virtual loss or after 63 completed sessions;
owned positions are then sold during an open-market cycle. A stopped/completed trial
cannot silently restart. It uses no leverage or short sales. Maximum entry notional
is $150 and the trial can create at most four order intents per session.

The trial is disabled until armed and is then serviced by `serve` / `run-cycle`.
Duplicate cycles share a database lease, and a lost order response is recovered by
the same client order ID before retrying. Its quantities participate in normal broker
reconciliation; symbols it holds or plans to acquire are reserved from new event-book
entries. Other event strategies retain their existing configuration. Source code,
the plan, order updates, and the status report are retained locally. The trial needs
the local Python process to remain running; it is not a Windows startup service.

## SEC purchase-disclosure research

Run `python -u -m finance_ai.cli insider-experiment` to reproduce the fixed Form 4
study in `config/insider_experiment_v1.json`. This uses the configured SEC contact
identity and Alpaca SIP historical market-data access. It creates no broker orders.

The parser joins as-filed submissions, owners, non-derivative transactions, and
footnotes from the SEC's published quarterly ZIPs. It keeps original Form 4 purchase
code P/acquisition rows for directly held common or ordinary shares, one officer or
director owner, a reported-false trading-plan flag, filing price at least USD 5,
disclosed qualifying purchases at least USD 500,000, and no more than seven calendar
days of disclosure delay. Joint-owner filings, amendments as new signals, unknown
plan flags, grants, sales, swaps, and identified private/plan notes are excluded.
Code P can include private transactions; the remaining rows are not independently
verified as exchange purchases. Exclusion counts and footnotes remain in the evidence.

A fixed accession-hash sample selects one eighth of eligible filings independently
of subsequent returns. The study buys at the first SPY trading-session open strictly
after the filing date and exits at the close of the twentieth session. Precise SEC
acceptance time is absent in the bulk tables, so same-day execution is forbidden.
It compares net stock returns with gross SPY over identical dates, at 10 and 30 bps
per transaction side. Validation filing dates are 2023, with a fixed retrospective
holdout from 2024 through September 2026. Missing prices stay missing in the descriptive
mean and are additionally penalized as a full loss in the eligibility check.

The run retains original SEC ZIPs and their published source URLs under
`data/sec_insider`, plus the declaration, normalized filings, cached prices, source
hashes, per-event results, missing-data coverage, and report under
`research_runs/sec-insider-purchases-v1`. Events overlap, so these averages are not
an investable portfolio curve or independent significance tests. Even a pass requires
portfolio construction, current-filing ingestion, and prospective paper validation.

## Fixed-rule historical strategy experiment

Run `python -m finance_ai.cli research-experiment --research-feed sip` to reproduce
the declared ETF regime experiment. SIP history must be available on the account;
the command does not silently substitute another feed. No broker orders are created.
The plan in `config/strategy_experiment_v1.json` fixes two hypotheses, time periods,
costs, and selection criteria. Signals use previous-session closes; executions use
the next open with adverse costs, and every period starts with equal cash. Prices
are current-vintage adjusted OHLC, so this is retrospective research rather than a
claim of pristine point-in-time market data.

The run directory stores the declaration before data capture, cached source prices,
hashes, the executed engine source, decisions, fills, equity curves, annual returns,
and a readable `report.md`. Every hypothesis is reported even when rejected. A
candidate is selected using validation only; the fixed historical holdout and higher
cost scenario then gate prospective paper eligibility. An eligibility result does not
enable trading automatically.

The first IEX capture failed coverage checks and was retained with its failure note.
The separate SIP run rejected both candidates: trend lagged SPY, while rotation's
aggregate gains were concentrated in too few calendar years. The rotation also had
a worse holdout drawdown. See `research_runs/etf-regime-research-v1-sip/report.md`.

## Benchmark event study

`python -m finance_ai.cli paper-performance` fetches a month of daily Alpaca paper
equity and adjusted SPY closes, joins completed session dates, and saves the raw
evidence plus a hashed manifest in SQLite. The report includes full-account return
(including idle cash), benchmark return, excess return, and drawdown. It withholds
results for missing dates or non-fill account activity pending cash-flow review.
This conservative first version does not adjust deposits, withdrawals, dividends,
or fees supplied as separate activity records. History from different paper account
identities is isolated. A cash account beating a falling market does not validate a
predictor. The comparison uses the configured feed (IEX by default), which can differ
from consolidated-market valuation.

`python -m finance_ai.cli collect-forecast-outcomes` captures historical minute bars
for already-archived directional predictions. Entry is the close of the first full
minute beginning after both decision time and archive time; exit is the close exactly
one forecast horizon later. Security and benchmark endpoints must have matching bar
timestamps. Missing or closed-session bars stay missing. Only whole-minute horizons
are supported; data are requested after the exit bar completes plus a 15-minute wait.
Each attempted capture is journaled and successful scores are immutable per policy.
No model predictions or trades are created by either measurement command.

Both collectors run in `serve` / `run-cycle` when Alpaca credentials are configured.
Account comparisons are cached for an hour, and forecast captures process at most
ten eligible predictions per cycle with hourly retries for missing data. Both paths
report measurement errors independently of trading reconciliation.

Run `python -m finance_ai.cli benchmark-evaluation --benchmark SPY --cost-bps 10 --materiality-bps 5`.
This read-only report compares directional security returns with the same-direction benchmark,
subtracts assumed round-trip costs, and uses a declared neutral band. It requires exact matching
stored baseline and outcome timestamps; missing benchmark pairs are counted, never filled.
The baseline must be at or after the forecast. Empty samples report `None`, not zero performance.
Overlapping events are not an investable portfolio and this report does not establish statistical alpha.
Current collection does not automatically acquire additional matched benchmark observations.

## Public official trade monitor

The **Reported support for companies and executives** panel reads the two local secondary news feeds. It flags selected support phrases attributed to Trump or named legislators in headlines. Each source URL appears at most once, using the earliest matching version. Other URLs can repeat a story. The recorded time is the collector timestamp, which can precede download completion for older archives. These are unverified headlines for review. They do not establish a transaction or trigger any trade.

Select **Public official trades** in the dashboard's Research workspace sidebar.
The new workspace imports normalized public disclosures, ranks explainable review
signals, displays documented connections, exports evidence packets, and preserves
append-only review notes in `public_official_trades.sqlite3` beside the configured
event database. The fictional example is isolated from saved records.

Download the JSON example from **Import disclosures** for the format. Required fields:
`id`, `official`, `office`, `owner`, `relationship`, `symbol`, `action` (purchase/sale/exchange),
`trade_date`, `disclosed_date`, `amount_low`, `amount_high` (whole USD), and `source_url`.
Non-self owners require `relationship_source_url`. Optional `event` contains `title`,
`date`, `symbol`, and `source_url`. Evidence links must use HTTPS. Imports are atomic
and idempotent; conflicting IDs are rejected. Amendments need new IDs and manual
review because reconciliation is not implemented.

Rules flag date proximity to importer-linked events, repeated owner/security trades,
large disclosed lower bounds, and disclosure delay. Scores are uncalibrated review
priorities, never findings or probabilities of wrongdoing. Source links and identities
are not independently verified; amount ranges are preserved. Coverage is import-only:
live collection, background alerts, market-return comparisons, portfolio baselines,
and automatic relationship discovery are not connected. Source access/reuse terms
must be reviewed when implementing future collection adapters.

Run focused checks with `python -m unittest discover -s tests -p test_official_trades.py`
from this directory after installing the project.

The implemented Finance AI roadmap, spanning rapid-event observation, paper execution, replay, point-in-time
backtesting, long-term research, and operations. This service:

- polls six first-class official-source adapters plus independent breaking-world-news and market-statement adapters;
- distinguishes scheduled releases from unscheduled announcements and preloads known release times;
- preserves source, publication, provider, retrieval, and analysis timestamps;
- stores immutable raw payload hashes and versioned events in SQLite;
- deduplicates repeated feed entries;
- aggregates similar reports into time-bounded event clusters;
- produces transparent, versioned impact estimates and sorts them high-to-low;
- maps a small deterministic set of event themes to liquid ETFs;
- reads Alpaca market data and schedules a detection baseline plus reaction snapshots;
- records predictions and `NO_ACTION` decisions;
- applies deterministic freshness, impact, confirmation, liquidity, and injection-safety gates;
- emits versioned, expiring `LONG_CANDIDATE`, `SHORT_CANDIDATE`, or `NO_ACTION` research theses;
- preserves causal explanations, evidence links, counterarguments, classifier versions, and rejection reasons;
- displays events, latency, reactions, provider health, and paper execution state in Streamlit;
- supports manually approved, tightly limited Alpaca paper orders with reconciliation and a kill switch;
- provides a disabled-by-default automatic paper pilot with category, confidence, cooldown, position, order,
  notional, health, and timed-exit controls.
- maintains a persistent company/asset security master and evidence-backed relationship graph;
- translates events into economic mechanisms and discovers directly and indirectly affected stocks even when
  those stocks are not named in the source;
- journals direction, directness, confidence, horizon, causal chain, evidence, and discovery path for every
  stock impact, and supplies longer-horizon impacts to long-term research as a capped secondary adjustment.
- reconstructs every research decision into a Phase 10 rejection funnel and records near-misses in a
  broker-isolated shadow ledger;
- distinguishes direct-event, causal/read-through, and macro/factor signals, with confidence decay across
  sourced graph hops;
- records reaction exhaustion, remaining-move, decay, point-in-time outcomes, and calibration sample size
  without fabricating missing bars, volume, volatility, or benchmark data;
- supports a broader weighted fundamental registry, dated research universes, constrained portfolio research,
  benchmark metrics, and explicit training/validation/out-of-sample periods.
- scores completed directional predictions at their exact declared horizon, persisting directional accuracy,
  Brier calibration error, and magnitude-range error with breakdowns by horizon, event type, source, security,
  and direction.

The initial graph is deliberately small and auditable in `config/company_intelligence.json`. It demonstrates the
general schema and discovery engine; it is not represented as comprehensive market coverage. Add relationships
only with public evidence, validity dates, and a defensible confidence value.

It deliberately has **no live-broker endpoint**. Paper execution and the automatic pilot are disabled by default,
and the broker is hard-locked to `https://paper-api.alpaca.markets`.

The default Phase 2 classifier is deliberately conservative and provider-independent. It only assigns a direction
for a narrow confirmed-easing pattern; ambiguous events remain `NO_ACTION`. A future model provider can implement
the `EventClassifier` protocol, but deterministic gates continue to run at the classification boundary.

Set `OPENAI_API_KEY` to enable the optional Responses API classifier and use `FINANCE_AI_OPENAI_MODEL` to select
its model. Requests use strict structured output, no tools, bounded source text, and `store=false`. Invalid output,
timeouts, unsupported symbols, and low-confidence candidates fail closed to `NO_ACTION`. Classification latency and
available token usage are persisted in the dashboard audit ledger.

Each captured market snapshot also updates a deterministic remaining-edge assessment. The dashboard distinguishes
missing baselines, monitoring, unconfirmed reactions, active reactions, and moves that have already reached the
estimated upper range. These assessments never create orders or retroactively rewrite the original thesis.

## Phase boundaries

Phase 2 includes versioned classification, surprise/freshness/authority gates, verified allowlisted security mappings,
HTTPS evidence validation, live quote age and spread checks, structured model output validation, thesis expiry,
reaction-aware effective status, latency/token auditing, and fail-closed provider behavior. Phase 3 adds a
paper-only broker adapter, deterministic limits, intent state machine, idempotency keys,
market-hours and asset checks, cash/position/order snapshots, cancellation, restart-safe reconciliation, and a persistent freeze state.
Phase 4 adds bounded automatic paper entries, persistent position monitoring, timed exits, cooldowns, small caps,
health shutdown, and complete decision journaling. Live trading remains intentionally absent.

Phase 5 adds latency-aware historical replay with immutable manifests and explicit unsupported-data results.
Phase 6 adds provider reliability/latency comparisons, cross-source clustering, and official-domain validation.
Phase 7 adds the point-in-time backtest kernel and dynamic-universe momentum workflow beside unchanged V3.
Phase 8 adds official SEC Company Facts, a feature registry, long-term screening, a separate research strategy book,
and thesis monitoring. Phase 9 adds health supervision, persistent alerts, and integrity-checked SQLite backups.

See [architecture.md](architecture.md) for current boundaries and [research.md](research.md) for curated evaluation results. Detailed local audit/run artifacts are not distributed.

## Setup

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -e .
Copy-Item .env.example .env
```

The application reads `.env` from the source checkout. Process environment variables override file values. Keep `.env` local and untracked.

Before polling SEC EDGAR, replace the placeholder `FINANCE_AI_USER_AGENT` with an application name and a real contact email, as required by SEC automated-access guidance. A rejected provider request is recorded in the provider-health ledger and does not stop other sources.

Initialize and run one collection pass:

```powershell
.venv\Scripts\python.exe -m finance_ai.cli init-db
.venv\Scripts\python.exe -m finance_ai.cli run-once
```

Run continuously:

```powershell
.venv\Scripts\python.exe -m finance_ai.cli serve
```

An agent-started background session, when present, records its launcher PID, start
time, and output/error log paths in `logs/goal-paper-session.json`. Each completed
cycle is written as one JSON line. A live process alone does not prove a completed
cycle; inspect its latest log line and the ledger health. This is a local process,
not a Windows startup service. The saved paper settings continue to apply.

`serve` is the unified supervised cycle: ingestion, intelligence backfill, health checks, Alpaca paper
reconciliation, and (only when both paper switches are enabled) bounded entries, monitoring, and exits.
GDELT DOC is used for broad discovery with a bounded Google News RSS fallback; original attribution and
transport metadata are retained. Set `FINANCE_AI_GDELT_ENABLED=false` to disable both broad-news adapters.

Reconcile the paper account without creating an order:

```powershell
.venv\Scripts\python.exe -m finance_ai.cli reconcile-paper
```

Evaluate any predictions whose exact-horizon reaction snapshots are now complete:

```powershell
.venv\Scripts\python.exe -m finance_ai.cli evaluate-predictions
```

This command never fetches prices and never places orders. It scores only already-stored observations whose
timestamps are at or after the original forecast; missing horizons remain explicitly unevaluated.

Paper execution remains disabled until `FINANCE_AI_PAPER_ARMED=true` is set. Risk limits are configured with
`FINANCE_AI_PAPER_MAX_ORDER_NOTIONAL`, `FINANCE_AI_PAPER_MAX_POSITION_NOTIONAL`, and
`FINANCE_AI_PAPER_MAX_DAILY_LOSS`. Manual dashboard orders require confirmation; explicitly armed automation can submit without a per-order prompt.

Run one automatic paper cycle after deliberately enabling both paper switches:

```powershell
.venv\Scripts\python.exe -m finance_ai.cli auto-paper-once
```

Automatic entries are restricted by `FINANCE_AI_AUTO_CATEGORIES`, confidence, daily order/notional caps,
concurrent-position limits, and symbol cooldowns. Provider health failures or reconciliation mismatches freeze
execution, and every skipped candidate is recorded.

Open the dashboard in another terminal:

```powershell
.venv\Scripts\python.exe -m streamlit run dashboard.py
```

## Official sources

- Federal Reserve Board releases and FOMC calendar.
- SEC current-filings Atom feed.
- Bureau of Labor Statistics releases and release calendar.
- Bureau of Economic Analysis releases and release schedule.
- U.S. Treasury press releases.
- White House news and presidential actions.

Each adapter owns its endpoints, polling interval, cursor, schedule parser where available, and source metadata. Provider failures are isolated and surfaced on the dashboard. Events retain official publication time, first detection time, full available source text, URL, category, scheduled status, expected release time, mapped securities, detection latency, and correction relationships.

The keyword mappings in `config/event_mappings.json` are intentionally small and conservative. They generate research candidates, not trades.

Reaction horizon `-1` denotes the price observed when this system first detected the event. Positive horizons are relative to the source publication/provider time. If a horizon was already missed, the service records a failed capture instead of substituting a current price.

## Impact predictions

Phase 1 uses a deterministic `heuristic-v2` estimate rather than pretending an uncalibrated AI can forecast precise returns. Each event receives:

- a 0–100 impact score and impact band;
- an expected **absolute** move range over a stated horizon;
- a confidence value;
- an intentionally `uncertain` direction;
- stored factors explaining the score.

The score combines a category prior with source authority, confirmed-action versus tentative language, breadth of mapped exposures, and publication-to-retrieval latency. Similar reports in the same category and a six-hour window are clustered using title-token similarity. These priors must be calibrated against the stored reaction outcomes before they are used in any paper-trading decision.

### Treasury releases

The [Treasury press release listing](https://home.treasury.gov/news/press-releases) supplies headlines and publication times. The collector accepts sb, sm and jy release IDs. It pairs a dated listing block with one release URL and keeps the original HTML. Missing, ambiguous or timezone-free timestamps cannot establish freshness. A page without recognized release IDs produces an ingestion error.

On December 15, 2026, the first corrected poll saved ten releases (sb0704 through sb0713). All ten listing times matched the individual release pages. All ten arrived more than 15 minutes after publication, so they are historical context only. A Treasury release is separate from a personal securities disclosure.

## Supplemental cash distribution estimate

Run `python -m finance_ai.trial_distributions` from the project root. This read-only command uses the existing trial ledger and [Alpaca corporate actions](https://docs.alpaca.markets/us/reference/corporateactions-1). It leaves the frozen price-return comparison, order sizes and buying power unchanged. It requests data only after the two legs have a valid comparison.

The estimate adds ordinary gross cash distributions to each leg using shares held before the ex-date. An ex-date purchase gets no accrual and an ex-date sale retains it. Cash is neither reinvested nor treated as spendable. The query extends 90 days on each side of the measurement interval because processing dates can differ from ex-dates. A December 2025 test recovered a SPY distribution with December 19 ex-date and January 30 processing date that the December-only query missed. Only ex-dates through the last measured session count.

Results remain provisional. Provider delays, corrections, withholding and processing outside the buffer can change the estimate. Rerun after the trial to catch late records. Special distributions in the holding interval and unsupported actions in the query window require review. A zero accrual means no qualifying distribution was found in the available records. This report never certifies economic total return.

The paper worker refreshes the supplemental estimate after execution checks once a matched comparison exists. The Paper trial view reads a local file beside the database with suffix `.distributions.json`. It reuses accruals for less than an hour only when the trial, plan, arming time, session and filled quantities still match. It applies them to the latest price comparison. Missing, expired or unreadable data hides the estimate while leaving the price chart available. The dashboard makes no market-data requests for this panel.

## Watchlist news

The local serve worker uses the existing news switch and Alpaca data connection to request up to 50 recent stories after the paper checks. The watchlist combines the corporate filing issuers, strategy funds, sectors and market context funds. The Paper trial view displays up to 25 locally observed headlines with source links. Ticker tags are provider associations and cannot establish materiality or direction.

The local archive beside the ledger ends in `.news.sqlite3`. An article ID is counted once. Changed headline metadata produces a revision. Only first observations within 15 minutes of a timezone-aware creation time count as timely. Missing timestamps, future creation times and revisions never qualify. The creation time is a vendor timestamp and may differ from the first public release. Similar stories under different IDs can repeat. This bounded poll may miss bursts or downtime. The cycle reports whether another page was available.

This feed is isolated from order submission, forecast selection and external classifiers. The first scan of 45 symbols returned 50 records, none timely. Raw news and links stay in the local archive.

## Uncertain paper trial submissions

The trial claims a planned order in SQLite immediately before sending it. A crash between the claim and the network call, a lost reply or a delayed broker lookup can leave a submission unresolved. The worker keeps looking up the original client order ID and does not repeat the submission. This can leave an order waiting indefinitely even when no request reached the broker.

For a persistent unresolved order, compare the original ID in the local trial journal against the paper broker's complete order history, including closed orders, fills and current positions. An empty open-orders list alone is insufficient. Keep the trial on hold if the histories disagree. Do not delete the journal, force the status to planned or submit a replacement. If broker history never resolves the original ID, manual reconciliation is required before resuming that trial.

## Measuring missed entry windows on Windows

From the project root with the editable environment active, run
`./scripts/measure-entry-sleep.ps1 -PythonExecutable (Get-Command python).Source`.
This read-only diagnostic compares Windows Power-Troubleshooter events with the
last 30 completed broker sessions and the configured trial window. It passes
sleep times through memory and prints only summary counts and the last three
trial classifications. It does not change power settings or place orders.

The two comparison windows begin at noon Eastern and 15 minutes before
the session close. The sample may include dates before the trial started.
Sleep counts describe hosting availability. Absence of a sleep record cannot
establish uptime, network access or order eligibility.

### Event entries near the closing bell

Before drafting a new automatic event order, the pilot requires a broker clock within 30 seconds of local UTC and more time remaining than the maximum holding period plus five minutes. The five minutes allow for polling and processing. This uses the broker's next close, including abbreviated sessions. A late fill, sleep or loss of connectivity can still prevent a same-day exit. This check does not restrict exits or the separate multi-day ETF trial.
