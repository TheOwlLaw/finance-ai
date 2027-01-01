# Which switches explain the session filter?

The [two-session rule](leader_sessions.md) improved on the original portfolio in the later history. Its smaller advantage over passive SPY was sensitive to decisions involving long Treasury bonds and gold.

Keep all funds in the original ranking. For each diagnostic, restore one fund whenever the filter would replace it with SPY. Preserve all other decisions and recompute turnover and costs. Use the same 63-session trials and 63 overlapping offsets. The table shows median mean excess returns in percentage points at 10 basis points per fill, July 2017 through December 28, 2026.

| Substitution disabled | vs original | vs SPY | Full rule minus modified rule |
|---|---:|---:|---:|
| None | +1.024 | +0.168 | 0 |
| DBC | +1.182 | +0.127 | -0.119 |
| EEM | +0.982 | +0.103 | +0.049 |
| EFA | +1.076 | +0.258 | -0.073 |
| GLD | +0.718 | -0.227 | +0.256 |
| IEF | +1.002 | +0.272 | -0.072 |
| QQQ | +0.825 | +0.063 | +0.148 |
| TLT | +0.259 | -0.584 | +0.750 |

The final column takes the median of within-offset differences. Subtracting two separate medians can give a different answer. Effects need not sum because adjacent selections change turnover.

## Checks on distinct starts

For each fund separately, begin on the first date its substitution would trigger. Wait 63 sessions before searching for the next start. Compare the full rule with that fund restored throughout each trial. Other funds can still switch. These cohorts can overlap across funds.

Switching away from DBC helped in three of five earlier trials and five of nine later trials. The mean effects were -0.624 and -0.499 percentage points respectively. At 30 basis points the effects remained negative. All three later TLT trials favored switching, too few to establish persistence. Across all offsets the TLT contribution changed sign between the earlier and later histories.

Keep the original paper plan and the separate December 29 disagreement test. This exploratory breakdown supplies no robust reason to substitute SPY for DBC. Run python -m analysis.session_sources using the local histories.
