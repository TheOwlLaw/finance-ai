# Private hosting review

Status: proposed, not provisioned. No credentials or local trading state have been uploaded.

## Proposed host and access

One Ubuntu 24.04 LTS VM, 1 vCPU, 2 GiB RAM, 50 GiB SSD. DigitalOcean's regular Basic plan is currently $12 USD/month, excluding tax, optional backups and excess usage. Pricing checked 2026-12-15 against https://www.digitalocean.com/pricing/droplets. This size is a starting estimate; measure memory and disk use before arming. No paid resource is created by this package.

Use a dedicated `finance-ai` system account, a single checkout at `/srv/finance-ai`, and its own virtual environment. Install editable (`.venv/bin/pip install -e .`) so the existing source-relative configuration paths remain valid. Retain data, logs, research_runs and backups on the VM's persistent disk. Do not use multiple replicas: the SQLite ledger and broker execution must have one active host.

Only SSH is reachable from outside. Permit port 22 only from the owner's IP or private VPN; use SSH keys and disable password/root login. Dashboard binds to loopback. Access it with:

```sh
ssh -N -L 8501:127.0.0.1:8501 OWNER@HOST
```

Then open http://127.0.0.1:8501. No public dashboard, domain or TLS proxy is required. The cloud provider still controls the underlying host.

## Review artifacts

`finance-ai@.service` runs the worker, filing collector and dashboard as separate supervised services. `service.py` has a fixed command allowlist, a per-role process lock, session identity records and append-only process logs. systemd restarts exited processes; stale provider responses do not trigger restarts or bypass execution gates. No units are installed or enabled automatically.

`host.env.example` contains no secrets and disables paper execution. Copy it to `/etc/finance-ai/host.env` only on an approved host, owned by root with mode 0600. systemd reads it before dropping privileges. Never commit credentials or put them into shell command arguments. The source checkout must have no `.env` file. Existing application paper-host restrictions and risk gates remain in force.

Linux CI validates the unit and starts the dashboard as the service user on a disposable runner with the empty example environment. The smoke test checks the readiness marker, the loopback-only listener, HTTP health, process replacement on restart, and clean shutdown. The approved host still needs its own startup and reboot checks.

`audit_migration.py` checks archive hashes and proposes path mappings read-only by default. Its optional `--review-copy NEW_FILE` uses SQLite backup to create a separate local snapshot, verifies the snapshot's referenced archives, and transactionally rewrites only its corporate filing paths. It refuses to overwrite an existing file. Keep its manifest and ledger copy in ignored local directories: both contain private paths or account state. A review copy made while the worker runs is a rehearsal, not the final handoff state. On validation failure retain the incomplete copy for diagnosis and choose a new output name when retrying.

## Before deployment approval

1. Review this cost, provider, SSH access and credential destination with the owner. Resolve the repository's reported dependency security alerts before deployment. GitHub attributed five critical alerts on the default branch to Pillow. The review branch requires Pillow 13 or newer alongside Streamlit 1.68 or newer. Check the remaining alerts separately. That archival environment list is not the runtime installer, which resolves dependencies from pyproject.toml. Verify the actual host dependency tree and rerun UI tests with a patched, pinned set. This proposal is not a production security certification.
2. Verify the chosen commit passes Linux/Windows CI. On the approved host, run an unarmed smoke test and check time synchronization, disk headroom and reboot recovery.
3. Create user and directories, install the selected reviewed commit and venv. Give the service user write access only to `data`, `logs`, `research_runs`, `backups`; source and environment stay administrator-owned. Install the unit in `/etc/systemd/system/`. Do not create the readiness marker or start services during review.

## Verify the paper policy before handoff

The generic example is for smoke testing. For an approved migration, use the installed project environment on the source host to generate a private template in an ignored directory. Choose an unused filename. The command refuses to overwrite a previous export.

```sh
python deploy/private/review_policy.py --export backups/policy-review.env
```

Keep the printed SHA-256 separately. It covers the frozen trial configuration and 14 effective settings including the quote feed, polling interval, news switch, risk limits and automated event policy. The trial uses SIP for historical bars independently of the live quote feed. The printed armed and automatic flags describe the invoking environment. The exported file always disables both switches, omits personal contact details and leaves credentials empty.

On the approved host, install the reviewed template as the protected host environment and replace the contact placeholder. Before adding any keys, run the following using the same service account and environment file as the worker. Substitute the source digest for REVIEWED_HASH.

```sh
sudo systemd-run --wait --pipe --collect --uid=finance-ai --working-directory=/srv/finance-ai -p EnvironmentFile=/etc/finance-ai/host.env /srv/finance-ai/.venv/bin/python deploy/private/review_policy.py --expect REVIEWED_HASH
```

Require a successful comparison and both effective flags false before proceeding to unarmed checks. A mismatch requires investigation. The digest excludes credentials, activation switches and ledger state. Verify account identity, order reconciliation and single-host operation separately.

## State handoff after approval

1. Keep cloud unarmed. Record the local trial ID, frozen plan hash, broker account fingerprint, cash, orders and fills. Reconcile with the paper broker. Never reset or re-arm a new trial to manufacture a fresh record.
2. Disable the local watchdog and all local auto-start mechanisms. Stop the verified local worker, filing collector, all research watchers and dashboard. Verify they remain stopped. Local and cloud must never both execute. Disable local paper flags and retain a local handoff record before enabling the cloud worker.
3. With writers stopped, make a consistent SQLite backup and run `PRAGMA integrity_check`. Transfer it and the complete evidence archives, frozen trial files, research_runs and configuration over SSH. Preserve a separate immutable local backup. Do not blindly transfer `.env`, venv, process session files or the entire working directory.
4. Run `audit_migration.py --review-copy NEW_FILE` against the quiesced source snapshot to rebase Windows archive paths for Linux. It verifies each referenced file's SHA-256, rewrites only archive paths on the copy, and emits a before/after mapping manifest. The local rehearsal verified 21 archive references. Repeat the check on the final handoff snapshot and confirm the referenced files resolve after transfer.
5. Verify database integrity, evidence hashes and the exact frozen trial hash on the host. Archive old session records outside active `logs/*-session.json`. Provision paper-only keys through the root-owned environment file after approval; check account identity and reconcile while execution flags remain false.
6. Install the `finance-ai@filings.service.d/10-research.conf` override beside the service template before starting the filings collector. Verify its UnsetEnvironment list includes both Alpaca keys and both execution switches. Retain the SEC contact and database path. After validation, create `/etc/finance-ai/ready`, start `finance-ai@dashboard` and `finance-ai@filings`, then the unarmed worker. Confirm recent completed cycles and healthy sources. Enable execution only after matching the existing local trial/risk settings and confirming the old host is disabled. Preserve the original entry window; missed windows are not backfilled.
7. Enable the three units for reboot only after restart checks pass. Establish off-host encrypted backups and test restore before calling the host unattended-ready. Optional backup storage is not included in the $12 estimate. Monitor source health, cycle age, disk use and broker reconciliation; a running process alone does not prove successful trading.

## Rollback

Stop and disable the cloud worker before any local restart. Reconcile broker orders and export a consistent cloud ledger/evidence snapshot back to the local host. Verify hashes and paths on a copy, then restore the same trial state. Never roll back to a stale ledger when orders may have been submitted. Keep both hosts unarmed if identity or reconciliation is uncertain.

Approval requested only after the remaining validation/migration gates are resolved. This package prepares review; it does not deploy or arm trading.

### Forward research rehearsal

From the repository root, choose a fresh private directory for each rehearsal.

```sh
python deploy/private/forward_snapshot.py . --review-copy backups/forward-review
python deploy/private/forward_snapshot.py backups/forward-review
```

The first command backs up the tagged news database through SQLite and copies dated cross-market forecasts, scores, indicative options, first-seen EIA releases, inventory scores and paired quote outcomes. Both EIA directories must exist. Quote outcomes can arrive before trade scores. When both exist they must reference the same release and identical signal. It checks database integrity, references to news versions, forecast hashes and links between observations. The second command compares the restored files with the resulting manifest. Keep a separate trusted copy of that manifest and compare it before verification on a destination host. Verify in staging before starting any writer.

The snapshot also requires the original dollar, leadership, sector volume and Array Digital registrations. It checks all four against their pinned hashes and copies dated price archives after checking registration links, calendar membership and raw data hashes. Zero price archives are expected before the first eligible close. Restore the original registration files even then, since a new registration cannot be created after the first open. Use the corresponding reviewed source revision for verification.

This supplements the ledger and corporate archive checks. It excludes other research directories, credentials and runtime state. A rehearsal with active writers can capture different instants across stores. Repeat with all writers stopped at the approved handoff, retain the original backup and transfer each dataset only once.

### Standalone collector rehearsal

After creating a fresh forward-review copy above, supplement it once and verify again without access to the source.

~~~sh
python deploy/private/watcher_snapshot.py backups/forward-review --add-from .
python deploy/private/watcher_snapshot.py backups/forward-review
~~~

Keep trusted copies of both manifests separately. Verify on staging before starting any services. The supplement copies the news review SQLite database with its poll history and the dated afternoon, official attention, headline quote, near-close and noon JSON archives. It checks the links between scores and registrations. A manual RSS dump is excluded because its imported first observations are already in the database. Stop all source writers for the final approved copy. Do not overwrite a partial rehearsal. Start with a fresh staging path.

The systemd template accepts 22 optional collector roles. Each uses a fixed log filename. Before starting collectors, install their overrides from the repository root and reload systemd.

```sh
for source in deploy/private/finance-ai@*.service.d/*.conf; do
  file="${source#deploy/private/}"
  sudo install -D -m 0644 "$source" "/etc/systemd/system/$file" || exit 1
done
sudo systemctl daemon-reload
sudo systemctl cat finance-ai@official.service finance-ai@ownership.service finance-ai@ownership-quotes.service
sudo systemctl cat finance-ai@form4.service finance-ai@form4-forward.service finance-ai@form4-liquidity.service
```

Confirm both the official and chip-policy overrides clear EnvironmentFile. The chip-policy collector uses public news only. The five additional price studies (chip-forward, commodity-forward, dal-window, revision-pair and open-comparison) stop after successful completion. Preserve their registration files and research archives before handoff. The open-comparison unit requires its original local registration under research_runs/open-comparison-v1. Verify each selected override with systemctl cat before startup. Installing overrides alone starts no jobs.

All research collector children explicitly disable automatic paper trading. Only the market data collectors inherit Alpaca credentials among these children. Those keys can still authorize paper orders and all services share a Linux account. Environment filtering limits accidental exposure and provides no user isolation. Measure total memory under load before enabling roles. The per-unit memory limit does not reserve capacity on the host.

| Role | Purpose |
| --- | --- |
| official | Public news intake |
| attention | Single-company move study, requires the official database |
| afternoon | Sector breadth registration and scoring |
| headline-quote | Opening liquidity replay, requires worker headline assignments |
| replay | Noon and near-close comparisons for premarket picks |
| ownership | SEC Item 3 review using the worker news ledger and configured contact |
| ownership-quotes | Array Digital daily and quote comparison using the pinned registration |
| form4 | SEC direct purchase intake using the worker ledger and SEC contact, with broker keys stripped |
| form4-screen | Next-session screen using the ticker mapping and delayed SIP quotes |
| form4-daily | First complete screen frozen per session and compared with SPY |
| form4-forward | Fixed five-session basket, exits after scoring |
| form4-liquidity | Fixed basket quote replay, exits after scoring |

Before any approved cutover, stop local writers and preserve the five Form 4 archives separately.
The watcher snapshot does not include them. Transfer only the reviewed data under
`research_runs/{form4-intake,form4-screen-v1,form4-daily-v1,form4-last-v1,form4-forward-v1,form4-liquidity}`
and `data/ownership_tickers.json` alongside the ledger. With writers stopped on both hosts, run
`python deploy/private/form4_check.py` from each checkout with its project environment.
Require the same file count and digest before starting collectors. This offline comparison
covers the five directories and ticker mapping. Verify the database separately.
Preserve the frozen calls even when the list is empty. Check the pinned forward registration
and prior liquidity archive before starting either finite study. Both require the on-failure
restart override. Check SEC contact configuration, then start intake, screen and daily
in order. Verify the dated daily file against the last local call before retiring local backups.

Start official intake before attention. Keep only one writer per role. Confirm the ownership override removes the Alpaca credentials and the ownership-quotes override restarts only on failure so the completed comparison stays stopped. The watcher snapshot includes prior headline reviews, closing checks, SEC reviews and Array quote evidence. The manual SEC XML audit cache stays on the source machine. The service launchers do not provision a machine, authorize transfers, or enable any service automatically.

### Five-session owner comparisons

The optional research roles `glng-pair`, `dal-owner`, `owner-clusters` and `owner-quotes` use the committed registrations in `analysis/`. Keep this directory with the checkout. Each reads Alpaca calendar and historical prices, disables paper execution in its child environment and stores results under `research_runs/`. Preserve these archives during migration. On an approved host install each matching `finance-ai@ROLE.service.d/10-research.conf` alongside the service template so the final successful exit ends the study. No role is enabled by this review package.

On Windows use `./scripts/start-research-watchers.ps1 -PythonExecutable (Get-Command python.exe).Source -InspectOnly` in the project environment to inspect existing processes. Omitting the inspection switch starts all missing research watchers. The launcher does not install a logon task or change power settings. Both comparisons can recover completed sessions from delayed historical bars after downtime. This cannot recover missed broker entries.

### Supplemental headline collector

The optional `purchase-context` role runs the additional purchase wording search. Install its `finance-ai@purchase-context.service.d/10-public.conf` override with the template to clear the credential file. It needs no broker access. Preserve `research_runs/official-review/purchase-context.sqlite3` separately from the registered attention study. This role remains disabled unless explicitly started.

## Storage and memory review

Run `python deploy/private/capacity.py` locally from the checkout. The December 20 rehearsal measured 13.64 GB of logical files, including 12.74 GB of backups. Allowing another copy of data for restore and 5 GiB for growth brings the estimate to 19.58 GB before the OS, environment and filesystem overhead. Review backup retention before migration. The estimate includes all existing backups without assuming any deletion.

On a populated Linux host, run `python deploy/private/capacity.py --host` during an unarmed load test. The check assumes one filesystem. It exits unsuccessfully below the restore and growth reserve or below 512 MiB available system memory. These are provisional review thresholds. Repeat at peak collection and during backup creation. A single snapshot cannot establish sustained capacity or authorize activation.

The optional downside unit tracks the December SPY prediction. Preserve both registration.json and history.json under research_runs/downside-dec24 before handoff. It checks the original input digest and exits after 21 completed sessions. It never submits orders.

## Independent overnight news collection for review

The optional [news unit](finance-ai-news.service) runs separately from
the trading stack. It only measures public headline availability. It does
not wake a PC, trade, or forward old headlines into the trial. This option
does not solve execution downtime. No cloud instance is required to test
one pass locally.

For a private Linux review host use a clean, read-only checkout and installed
package under /srv/finance-ai with the Python environment at .venv. Keep
broker keys, host.env, .env and all existing trading data off that host.
This unit has its own dynamic user and persistent state directory. It
needs outbound news access and no inbound port. Review the unit with
systemd-analyze verify before any installation. Linux service startup
still needs validation on the intended host.

For one pass in a clean environment without brokerage variables, run
`python -m finance_ai.news_only research_runs/news-only`. Continuous
mode adds `--watch` and alternates purchase and endorsement searches
with a 150-second pause after each attempt. Each successful search writes
first receipts by query and URL. Repeated URLs keep the first headline.
The polls table records counts and failure types. Inspect the SQLite
archive with the following query.

```sql
SELECT kind, timing, count(*) FROM timing_review GROUP BY kind, timing;
```

The first successful poll per query establishes a baseline. Subsequent
RSS dates are compared with receipt time. GDELT indexing timestamps
remain a separate category. The six-hour label describes timing only.
Duplicate reporting across URLs, stale publications and speculative
claims still require review. Compare observed times across hosts only
when the same URL and headline match. Never overwrite local observations.

### Compare first receipts on the research PC

Run `python -m analysis.news_receipts research_runs/news-only/headline-timing.sqlite3`
against a consistent local copy of the news archive. The comparison opens
both databases read-only. It counts each URL once, checks the first local
news version, and requires an identical headline and RSS timestamp.
Baseline, older, unmatched and ambiguous reports cannot earn a timing win.
The separate preexisting RSS count overlaps those exclusion categories.

A positive median lead means the standalone collector was earlier on
matched reports. Only headlines passing the purchase or support language
check can count as crossing the six-hour boundary. Neither measure
establishes trade eligibility, return or causality. Keep clocks synchronized
across hosts. Unmatched reports need follow-up and are never assumed wins.

For a session-only Windows comparison, run
`./scripts/start-news-timing.ps1 -PythonExecutable /path/to/python.exe`
from the project in PowerShell 7. The launcher checks for an existing
watcher and gives the hidden process a minimal environment without broker
settings. It uses the current Windows account, so it does not isolate
filesystem privileges. There is no startup registration or wake task.
Sleep can interrupt both collectors. A request lasting ten minutes or
longer, running backward in time or containing a receipt outside the
request interval is logged as interrupted and contributes no headlines.

## Forecast scoring after the December 26 checkpoint

The optional `finance-ai@forecast.service` runs the same forecast scorer as
the Windows recovery job. Keep the instance override with the template.
It checks for the original December 23 market snapshot, two measured
outcomes and the first late-target registration before startup. These
presence checks supplement the scorer's own record validation.

For an approved handoff, stop local recovery and writers before taking
the final snapshot. Preserve the news SQLite archive next to the ledger
using its .news.sqlite3 suffix, the cross-market-shadow-v1 snapshot,
forecast-outcomes, late-targets-v1 and late-target-sector directories.
Retain prior serve and goal-paper logs privately for historical coverage.
New Linux worker logs are read alongside those files. Missing logs
leave the corresponding coverage uncertain.

The forecast process receives market data credentials with both paper
enable flags forced off. It exits after scoring or at the January 28 UTC
deadline and restarts only on failure. Its process lock is local to the
host. It does not coordinate machines or prevent another trading worker
on Windows. Keep the cloud trading worker disabled until local execution
and automatic recovery are stopped and broker reconciliation passes.

### Offline forecast verification

The forward snapshot includes the scorer's three research directories.
From the reviewed checkout with the project installed, run
`python -m deploy.private.verify_forecasts PATH_TO_RESTORED_FORWARD_COPY`
before starting services. The command verifies the existing manifest,
reconstructs the original basket and follow-up registrations from archived
stories, checks the momentum input and recalculates saved outcomes and
sector comparisons. It expects at least the December 26 checkpoint.
A pending momentum result is expected until its prices have been saved.
Keep the original source manifest separately for comparison. The local
manifest alone cannot establish provenance if the entire copy is replaced.
