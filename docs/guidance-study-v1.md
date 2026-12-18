# Explicit guidance study: rejected

The frozen `config/guidance_experiment_v1.json` declaration preceded price retrieval. The historical experiment examined original Item 2.02 earnings filings for seven current issuers from January 2024 through September 2026. This is exploratory retrospective research: the current-company universe and wording parser prevent an untouched historical holdout claim.

Collection found 77 eligible primary filings and captured 103 of 113 selected exhibits. Nine oversized JPM supplements and one unreadable MSFT document failed the original capture bounds. Those gaps fail the complete-source gate; they are not silently treated as neutral news. The bounded historical SEC index fallback preserves the initial archive coverage failure and its provenance.

Six filing events were selected by the original V1 wording parser. Five were Walmart, one Microsoft. The portfolio held a SPY core and funded each 20% stock tilt by selling SPY, with at most three concurrent tilts. Entry waited a full intervening session after disclosure; exit was the fifth holding close. Both funding legs incurred costs, including the initial/final portfolio trades.

| Per-transaction cost | Portfolio return | Gross SPY return | Excess |
|---|---:|---:|---:|
| 10 bps | 65.36% | 65.30% | +0.06 percentage points |
| 30 bps | 63.13% | 65.30% | -2.17 percentage points |

The endpoint is January 2, 2024 through October 30, 2026. These are descriptive complete-case simulated returns, not established alpha. The original gates rejected the study for source gaps, too few events and issuers, and negative five-session excess/annual portfolio excess in 2025 and 2026. The secondary 20-session diagnostic cannot rescue the primary result. No trading configuration or prospective trial was changed.

## Semantic audit and parser versioning

After the original run, a text audit identified a false positive in Microsoft's July 30, 2025 filing: historical EPS "increased 16%" was joined to a later Business Outlook heading. V1 incorrectly interpreted that as raised guidance. The six-event V1 result remains rejected and preserved; removing the false positive after observing returns would change the experiment.

The default parser is now `explicit-guidance-statements-v2`. It preserves HTML block boundaries and rejects the observed historical-percentage bridge and modal future phrasing. Regression tests retain V1 replay behavior and check valid guidance revisions still match. A new parser is a new research version, not evidence of better returns. The frozen study explicitly selects V1; previously stored captures retain their original version and are not silently rewritten.

Raw SEC bodies, capture hashes, selection snapshots, result hashes and source snapshots remain in the ignored local `research_runs` archive. Reproduction requires SEC access and licensed price data; no broker credentials or raw account state are published.
