# Architecture

## Evidence before execution

`providers/` collects official events, optional news, market data, and SEC disclosure archives. The SQLite ledger records original evidence, versions, retrieval times, and derived decisions. The mapping and intelligence layers connect events to securities; classification and reaction gates decide whether a directional hypothesis is eligible.

`strategy_experiment.py` and `insider_experiment.py` run declared historical studies. Their availability and execution assumptions differ and are documented in each plan. Research does not submit broker orders.

## Two paper workflows

The event pilot in `automation.py` operates on eligible event theses with allowlists, caps, cooldowns, reconciliation, and time/stop/catalyst exits. It is disabled in the example configuration.

The prospective engine in `paper_trial.py` implements a separate frozen experiment with strategy/control virtual books. It journals signals, decisions, reservations, intents, broker updates, and valuations. A database lease prevents overlapping trial cycles; deterministic client IDs support recovery after a lost order response. Reservations keep new event entries away from trial-owned symbols.

`execution.py` and `providers/alpaca_paper.py` restrict execution to `https://paper-api.alpaca.markets`. Entries are bounded; managed exits use owned share quantities. Reconciliation compares ledger fills with broker state and freezes execution on unexplained discrepancies. A paper account can still be affected by other clients: use a dedicated account where possible.

## Measurement

`forecast_capture.py` captures eligible forecast endpoints after the decision/archive timestamps. `performance.py` compares daily account equity with SPY when cash-flow and coverage checks permit. `trial_ledger.py` reconstructs the strategy/control books from fills; the dashboard reads this local ledger rather than placing broker calls while rendering.

Trial marks are price returns after additional modeled costs. Dividends are not allocated, so these are not verified economic total returns. Idle account cash outperforming a falling benchmark is not evidence of forecasting skill.

## Operational limits

The worker is a local process, not a managed service. It needs network access and must stay running through its execution windows. Paper fills differ from real execution. Historical constituent, borrow, halt, and corporate-action truth are not comprehensive. The legacy event pilot still needs broader coverage of live partial entries and ambiguous failure paths; the initial release is experimental, not an audited unattended trading service.

An optional per-user Windows logon task supervises missing local processes without changing trading configuration. Corporate filing research runs independently so SEC requests do not block the paper cycle. Its 8-K item categories are evidence-navigation features, not directional signals or automatic trading inputs. See [corporate-filings.md](corporate-filings.md).

The filing collector separately archives selected same-accession exhibits. Versioned guidance-wording extraction preserves exact source offsets and retains mixed/ambiguous directions. It produces research features rather than trade approvals or consensus-surprise measurements; repeated mentions are grouped under the filing accession. The corpus is not a retrospective record of what the algorithm knew before its actual captures.

## Repository boundaries

Git includes source, configuration declarations, synthetic tests, and curated documentation. Local `.env`, databases, broker snapshots, datasets, backups, and generated research directories are excluded. GitHub Actions uses no paper-account credentials and does not run a trading worker.
