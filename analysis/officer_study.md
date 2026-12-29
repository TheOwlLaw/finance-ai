# Leadership and compensation filings

**Research decision** — Keep Item 5.02 out of the trading rule. The direction changed between years even after removing individual issuers.

Run `python -m analysis.officer_study` with the local corporate filings archive and SIP history. The December 29 snapshot contained 119 unique Item 5.02 filings since 2025. Restrict to single-ticker issuers and 8-K filings with no other items except optional exhibits (9.01). Count each issuer once per entry session. This yields 89 observations across 20 issuers with complete prices through December 23, 2026.

Use the first regular open at least one hour after SEC acceptance. Measure adjusted open-to-close percentage return minus SPY, averaging across issuers each day and then across days. Repeat for the same stocks five sessions earlier. All gaps below are percentage points before costs.

| Entry year | Events | Days beating SPY | Mean | Median | Five sessions earlier | Mean excluding one issuer at a time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2025 | 38 | 18/37 | -0.374 | -0.030 | -0.272 | -0.463 to -0.213 |
| 2026 | 51 | 27/47 | +0.261 | +0.314 | -0.010 | +0.094 to +0.372 |

The cached universe is selected retrospectively. Acceptance time approximates availability. The filing category mixes appointments, departures and compensation decisions. Other announcements can coincide. These exploratory returns cannot establish a causal effect or predict fills.
