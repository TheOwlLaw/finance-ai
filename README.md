<div align="center">

<img src="docs/assets/hero.svg" alt="Finance AI — signals, evidence, paper trading" width="100%">

# Finance AI

**From public information to testable trading hypotheses.**

An event research engine, a paper execution ledger, and a benchmark you cannot hand-wave away.

[![Tests](https://github.com/TheOwlLaw/finance-ai/actions/workflows/tests.yml/badge.svg)](https://github.com/TheOwlLaw/finance-ai/actions/workflows/tests.yml)
[![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-22C55E)](LICENSE)
[![Execution](https://img.shields.io/badge/execution-paper%20only-0F766E)](docs/architecture.md)
[![Status](https://img.shields.io/badge/status-experimental-F59E0B)](docs/research.md)

[Quick start](#quick-start) · [Architecture](docs/architecture.md) · [Research results](docs/research.md) · [Operations](docs/operations.md) · [Contributing](CONTRIBUTING.md)

</div>

## Research the signal. Measure the result.

Finance AI investigates whether public events and disclosures contain useful trading information. It archives what was known and when, turns events into explicit hypotheses, and tests execution through Alpaca paper trading. A Streamlit dashboard exposes the trial state, orders, fills, and comparison with SPY.

**No strategy in this release has established a persistent market-beating edge.** Historical rejections are retained, and the current forward trial is exploratory. This is research software, not an investment recommendation.

## What is inside

| Capability | What it does |
| --- | --- |
| **Public event intelligence** | Seven official-source adapters including NASA procurement notices, optional GDELT news, deduplication, source health, and event version history. |
| **Company and asset mapping** | Deterministic relationships connect events to candidate securities and causal explanations. |
| **Auditable predictions** | Rule-based classification, optional model classification, decision traces, availability timestamps, and exact-horizon outcome capture. |
| **Disclosure research** | A reproducible SEC Form 4 purchase study with declared filters, delayed entries, costs, and missing-price accounting. |
| **Corporate filing corpus** | Targeted SEC 8-Ks and linked releases, issuer/ticker checks, event categories, evidence-linked guidance wording, and actual retrieval timestamps. |
| **Paper execution** | A fixed Alpaca paper host, explicit arming, bounded orders, idempotent client IDs, fill accounting, and reconciliation. |
| **A real comparison** | Separate virtual strategy and SPY allocations, broker paper fills, modeled costs, and transparent limitations. |
| **Local dashboard** | Trial state, verified worker health, next window, positions, fills, comparison chart, and a confirmation-required stop request. |

## How it works

```mermaid
flowchart LR
    A[Official sources & disclosures] --> B[Timestamped evidence ledger]
    B --> C[Mapping & hypothesis gates]
    C --> D[Historical research]
    C --> E[Bounded paper execution]
    E --> F[Orders & fills]
    F --> G[SPY comparison & dashboard]
    D --> G
```

Raw evidence, predictions, broker acknowledgments, and measured outcomes are separate records. Missing data withholds a result instead of becoming a successful prediction. [Read the architecture →](docs/architecture.md)

## Quick start

Use **Python 3.12** from a source checkout. Create and activate a virtual environment using your shell, then:

```sh
 git clone https://github.com/TheOwlLaw/finance-ai.git
 cd finance-ai
 python -m venv .venv
 # Windows PowerShell: .\.venv\Scripts\Activate.ps1
 # macOS / Linux: source .venv/bin/activate
 python -m pip install -e .
 python -m finance_ai.cli init-db
 python -m streamlit run dashboard.py --server.address 127.0.0.1
```

Open the [local control center](http://127.0.0.1:8501). Compare paper returns with SPY, export matched valuations and review one-session prediction results. The chart appears after both allocations have comparable prices.

**Pause paper orders** blocks new submissions across the app, including exits. Working orders may still fill. Resume requires confirmation and leaves independent safety holds intact. **End this trial** asks the worker to cancel pending buys and close the trial's positions when trading is allowed. Keep this dashboard on localhost.

A fresh checkout has an empty local ledger; it does not include the maintainer's account, credentials, trial, or downloaded market data.

### Configure data access

Copy `.env.example` to `.env`. Supply your own Alpaca credentials for data and paper operations, and set `FINANCE_AI_USER_AGENT` to a descriptive application name and contact email for SEC requests. Historical experiments may require Alpaca SIP access.

```sh
python -m finance_ai.cli run-once       # collect an event batch
python -m finance_ai.cli trial-preview  # inspect the fixed trial target; no order
python -m finance_ai.cli filings-scan   # capture corporate filing evidence; no broker access
```

Leave the example execution switches disabled while exploring. The trial requires explicit arming and a healthy reconciliation; running the dashboard alone does not execute it. [Setup, arming, stopping, and service operation →](docs/getting-started.md)

## Evidence, including the failures

| Experiment | Observed result | Status |
| --- | --- | --- |
| SPY 200-day trend / cash | Trailed SPY in the validation and later historical periods. | Rejected |
| Cross-asset 126-session momentum | Higher aggregate historical return, but failed the original consistency and drawdown requirements. | Rejected |
| SEC insider purchase disclosures | Validation excess faded under higher costs; later historical excess was negative. | Rejected |
| Momentum versus SPY forward paper trial | Frozen exploratory plan; no performance claim at initial publication. | Awaiting observations |

These labels describe the original studies, not universal judgments about the signal families. Historical selection, data coverage, overlapping events, and dividend treatment limit interpretation. [Methods and numerical results →](docs/research.md)

## Development

```sh
python -m unittest discover -s tests -v
python -m unittest discover -s ui_checks -v
```

Tests use synthetic fixtures and fake broker clients. GitHub Actions runs the backend and dashboard suites on Linux and Windows. Credentials are not required by either suite.

```text
config/          Declared experiments, event mappings, company relationships
src/finance_ai/  Ingestion, hypotheses, research, paper execution, ledgers
 tests/          Backend and accounting regression tests
ui_checks/       Streamlit AppTest checks
scripts/         Local Windows service and dashboard helpers
docs/            Setup, architecture, methods, and operational details
```

Local `.env`, datasets, databases, research-run artifacts, broker logs, and backups are excluded from Git. Only source, declared configurations, synthetic test fixtures, and curated documentation are published.

The **Corporate filings** workspace browses the local 8-K corpus. `filings-watch` collects it every 15 minutes in a separate process. [Coverage and interpretation →](docs/corporate-filings.md)

## Roadmap

- [x] Public-source ingestion, evidence history, and hypothesis gates
- [x] Historical study runners and benchmark-aware measurements
- [x] Alpaca paper integration, order recovery, and quantity accounting
- [x] Prospective trial engine and local monitoring dashboard
- [ ] Complete a prospective observation period and publish its evaluation
- [ ] Investigate additional hypotheses under newly declared evaluation rules
- [ ] Improve total-return treatment and operational lifecycle coverage

See [CONTRIBUTING.md](CONTRIBUTING.md) for development expectations and [SECURITY.md](SECURITY.md) for private reporting. Distributed under the [MIT license](LICENSE).

### Checking headline arrival times

Run `python -m analysis.world_news_overlap` from the project root with the local research database configured. The read-only report considers closed, valid search pairs. Each normalized headline belongs to the search that first found it, with same-interval ties counted separately.

The report checks all recorded event versions for matching title text in the 24 hours before the pair finished and the next 15 minutes. An unresolved title remains pending until the window closes. A missing match can reflect a different headline for the same story, a collection gap, or filtering. These counts measure coverage and cannot establish predictive value.

On the Paper trial page, expand World news and select **Compare with the trader's recorded headlines**. The full-polling count includes only unmatched titles whose 15-minute follow-up had a successful, nonempty Breaking World News search finish in each five-minute interval. Searches must start and finish inside the follow-up. This checks collection activity without assuming that any particular article was available.

Run `python -m analysis.world_news_screen` for a separate live comparison of the standard and one-hour RSS searches. It samples the standard search first, deduplicates fresh titles, and applies the local mapping, impact and direction rules at receipt. Rejection counts can overlap. This diagnostic skips liquidity checks, writes nothing to the paired study, and cannot submit orders. A single snapshot cannot establish which search is better.

### QQQ as a secondary price reference

On the Paper trial page, expand **Shared-period returns vs SPY and QQQ**.
All three series start at zero at the first shared paper valuation. The
strategy and SPY use their recorded equity at each observation. QQQ uses
a consolidated historical midpoint at the same timestamp with the trial's
age and spread limits. No QQQ order is sent for this comparison.

The local monitor checks for completed sessions after 4:16 p.m. Eastern
and uses the last recorded valuation for each day. The last observation
may precede the close. An unavailable initial quote prevents the series
from starting. Missing later points are counted and omitted. The reference
excludes fees, dividends and split adjustments. It cannot measure total
return across a split. The primary SPY trial still measures performance
from initial capital including modeled costs.

The forecast worker checks this reference when running on Windows.
For an existing worker started before this feature, run
`python -m finance_ai.trial_qqq --watch` from the project root. The
separate collector checks every 15 minutes until April 2, 2027 UTC.
