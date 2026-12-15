# Getting started

## Install from source

Use Python 3.12. Clone the repository, create and activate a virtual environment, and run `python -m pip install -e .` from its root. Editable installation is intentional: configuration and dashboard assets are read from the source checkout. This release is not a standalone published wheel.

Copy `.env.example` to `.env` and keep it local. The dashboard can display an empty ledger without credentials; Alpaca-dependent commands need your own keys. SEC requests need a descriptive user agent with your contact email. Data entitlement requirements vary; the historical studies request SIP daily bars.

```sh
python -m finance_ai.cli init-db
python -m streamlit run dashboard.py --server.address 127.0.0.1
```

The default **Paper trial** view shows local state. A fresh checkout has no armed trial and no inherited account data. The public-official monitor supports imported disclosures; it is not an automatic congressional trade feed.

## Observe and research

```sh
python -m finance_ai.cli run-once
python -m finance_ai.cli health
python -m finance_ai.cli research-experiment
python -m finance_ai.cli insider-experiment
```

The last two commands download data and may take substantial time. Their declarations are in `config/`. Results, data caches, source manifests, and reports are local and ignored by Git. Missing data or entitlement is a coverage failure, not a strategy result.

## Run a prospective paper trial

Read `config/paper_trial_v1.json` and [the research notes](research.md) first. This trial was selected after historical inspection and is exploratory.

1. Configure your own Alpaca paper credentials and use a clean, reconciled paper account.
2. Set `FINANCE_AI_PAPER_ARMED=true` locally. Keep `FINANCE_AI_AUTO_PAPER_ENABLED=false` unless you also intend to enable the separate event pilot.
3. Run `python -m finance_ai.cli reconcile-paper`, then `python -m finance_ai.cli trial-preview`.
4. Explicitly arm with `python -m finance_ai.cli trial-arm`.
5. Keep `python -u -m finance_ai.cli serve` running. The dashboard alone does not run the worker.

The fixed plan allocates $100 virtual cash each to a momentum book and a SPY control inside the same paper account. It allows entry/rotation only 5–15 minutes after the regular open, checks quote freshness/spread, and applies additional modeled costs. It stops at the declared strategy loss limit or evaluation horizon. A missed window is not replaced with a fabricated fill.

`trial-status` reads the books; `trial-stop` requests cancellation and liquidation. The dashboard stop form writes the same local request. Liquidation requires an eligible open-market worker cycle: neither a stopped computer nor a closed market can execute the request immediately.

## Local helpers

The PowerShell helpers under `scripts/` support the maintainer's recorded Windows sessions. Pass `-PythonExecutable` to select your environment. The restart helper requires an existing session record and a verified closed, flat account; it is not a first-run installer. Use the direct commands above for initial setup.

Optional per-user Windows recovery is available through `scripts/install-local-watchdog.ps1`, using system Windows PowerShell. It maintains the already-configured paper worker, filing collector, and local dashboard while logged in; it does not arm trading. See [corporate-filings.md](corporate-filings.md#windows-service-recovery) for operation and disabling it. There is no remote hosting or pre-login system service. Bind the dashboard to loopback: this release has no dashboard authentication layer.

Treat the logon installer as experimental: its initial local scheduled launch was not verified and the task is disabled locally. Verify an actual new watchdog heartbeat before relying on reboot recovery. Manual worker and watchdog launching were verified independently.

See [operations.md](operations.md) for the detailed development and operational record. Some paths and dated observations there describe the original local installation rather than a fresh checkout.
