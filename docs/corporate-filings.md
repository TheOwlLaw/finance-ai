# Corporate filing research

The headline SEC feed can identify that a filing exists without retaining the primary filing text. This collector adds targeted issuer submission history and readable 8-K primary documents to the local research corpus.

```sh
python -m finance_ai.cli filings-scan
python -u -m finance_ai.cli filings-watch
```

The watch command runs every 900 seconds in its own process, independently of the paper worker. It needs the configured SEC contact user agent, but no Alpaca or model credentials. Configure the current issuer watchlist and request/document bounds in `config/filing_research.json`. It uses the [SEC submissions API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces), then fetches validated primary-document URLs from the SEC archive.

## What is captured

- Original 8-K and amended 8-K/A documents under distinct accession numbers.
- Filing date, the API's reported acceptance-time string, and separate metadata/content retrieval timestamps.
- Item codes and neutral categories for earnings, agreements, acquisitions/disposals, debt, impairments, bankruptcy, cybersecurity, auditor changes, nonreliance on financial statements, and leadership/compensation.
- Raw response hashes, local response archives, and readable primary-document text. Truncated text and pending backfill are explicit.
- Per-issuer/document errors and scan coverage, including partial failures.
- Selected linked press releases, financial presentations, and CFO commentary from the same SEC accession directory, each with its own retrieval time, response hash, text, and versioned guidance-statement features.

Browse **Corporate filings** in the dashboard. Filtering, reading, and downloading captured evidence use the local ledger and do not call the broker or SEC.

## Interpretation

Item categories are research flags, not directions or trading approvals. Leadership/compensation can mean a routine compensation change, not an executive departure. An agreement can be favorable, unfavorable, or immaterial to returns. The collector does not route text into the existing directional trading policy and does not modify the frozen momentum trial.

The SEC explicitly notes that its [acceptance timestamps do not identify first public availability](https://www.sec.gov/about/webmaster-frequently-asked-questions). The raw reported acceptance string is retained for inspection, not substituted for our observation time. Previously filed documents downloaded today cannot be treated as evidence our algorithm possessed earlier. Any future prospective forecast must also occur after capture, and a historical study needs its own availability assumptions and point-in-time universe.

The primary document may refer to an earnings release or agreement in a linked exhibit. The collector now follows selected HTML/text press-release, presentation, CFO-commentary, and explicitly numbered Exhibit 99 links inside the **same issuer/accession directory**. Duplicate and fragmented anchors are coalesced by URL. External sites, other filings, query/fragment links, PDFs, and unsupported paths are not followed. Limits bound both per-filing selection and the number fetched per scan. Pending scan backfill and links excluded by the fixed per-filing cap are reported separately. A missing exhibit or partial scan does not establish an absence of company news.

Each exhibit's first saved capture time is separate from its parent filing's capture time. Capturing a linked release later does not backdate access to its contents. Existing evidence rows are not refreshed into an earlier view. Raw archives remain local and hashes are checked before using parent content for link discovery.

The versioned `explicit-guidance-statements-v2` parser records narrow, explicit wording such as raises/lowers/reaffirms guidance or outlook, with exact text offsets and surrounding evidence. Negated, modal, comparative, and unrelated-object phrases are withheld. It preserves HTML block boundaries and rejects a historical growth phrase joined to a later outlook heading. It does not interpret numerical outlook tables, identify analyst expectations, verify every statement's subject, or infer a stock-return direction. Narrow grammar misses valid statements and can still misclassify unusual prose; source inspection remains necessary. Original V1 captures remain unchanged for replay. [Historical study and semantic audit](guidance-study-v1.md).

Repeated headline/body wording and repeated exhibits are **not independent signals**. The read model summarizes captured wording at the filing-accession level; differing directions remain mixed rather than being collapsed into a buy/sell decision. Amendments retain separate identities and must not be treated as independent original earnings announcements in a future study. No forecast or order is created from these matches. Text flags alone have no demonstrated predictive edge. Polling is bounded, not a low-latency dissemination subscription; the watchlist is a current research universe, not a survivorship-free historical security master.

## Issuer identity and coverage

The requested CIK must match the response, and the configured symbol must appear in that issuer's reported ticker list. A mismatch withholds the issuer rather than silently attributing documents. The first live scan caught an obsolete XOM mapping after its 2026 holding-company reorganization; the watchlist now uses the [current SEC issuer](https://www.sec.gov/edgar/browse/?CIK=0002115436&owner=include). It must not be applied retrospectively to periods before that issuer existed.

The initial verification captured 11 recent primary documents across the eight configured issuers after correcting that identity mismatch. The exhibit backfill then captured nine linked documents with no remaining requested backfill or source errors. Two explicit revision-wording matches came from a single Walmart release (headline and body); they represent one filing event. NVIDIA's numerical outlook was not converted into an invented revision. These are information-access/parser observations, not returns or prediction results. The filings were from earlier dates and do not become newly published news because we downloaded them later. Raw corpus data, account records, and generated run artifacts remain local and untracked.

## Windows service recovery

`scripts/ensure-local-services.ps1` starts missing paper/filing workers and the loopback dashboard. It checks saved PID plus creation time, refuses untracked duplicate workers, and never kills a live worker based on a delayed cycle. It does not arm trading, reset a trial, change `.env`, or clear execution freezes. The normal broker/health checks still determine whether an existing armed configuration can submit.

`scripts/install-local-watchdog.ps1` registers a per-user Task Scheduler action at logon using the system Windows PowerShell executable, independent of the Codex application's shell. It runs a hidden watchdog that checks services every minute while the user session is available. The installer accepts `-PythonExecutable` for another working environment. The machine must remain awake, connected, and logged in; this is not remote hosting or a service that runs before login.

The installer copies only the two service helper scripts into a local application-data directory and passes the source project explicitly; it copies no credentials or datasets. Verify a new heartbeat from the scheduled process after installation. In the initial local check, manual watchdog launching worked but scheduled launching did not produce a heartbeat. The local scheduled task was disabled pending diagnosis; a manually launched watchdog is used instead. Automatic recovery after a future reboot is **not verified**. The registration result or task state alone is not proof of working recovery.

Task names begin `FinanceAI-LocalServices-` followed by a project-path hash. Inspect the task and `logs/local-watchdog-status.json` for evidence. To stop automatic recovery, disable the task in Task Scheduler and stop its running instance before stopping the worker processes. Pausing the Codex goal alone does not stop an armed external paper worker or uninstall this task.

## Expanded coverage and numeric outlooks

On December 15, 2026 (Winnipeg), the live watchlist grew from 8 to 22 issuers using the 14 names from the historical expansion. Two bounded scans verified all 22 identities and completed the 30-day backfill of 26 filings and 20 selected exhibits. Five filings included Item 2.02. These captures cannot be backdated into trading decisions.

The Corporate filings view computes full-year ranges when a selected exhibit contains an explicit standalone line with a year, metric, guidance range and dollar endpoints. Revenue needs a million or billion scale. Adjusted diluted EPS uses dollars per share. The review parser retains offsets and exact wording and leaves archived claims unchanged. It ignores tables, split lines and unsupported formats.

The [Pfizer exhibit](https://www.sec.gov/Archives/edgar/data/78003/000007800326000139/pfe-12152026xexh99.htm) illustrates why this distinction matters. Three reaffirmation matches in one filing refer to the same year. Two separate numeric ranges describe the next year. Neither midpoint establishes a surprise without a comparable earlier estimate.
