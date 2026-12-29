# Does smoothing the trailing-year selection help?

The December 28, 2026 signal still selects QQQ. Among the last 21 daily decisions QQQ received nine votes, SPY seven and the momentum rule five. The dates share almost all their inputs. This count measures sensitivity to the trailing window, not independent forecasts or a probability.

Every 21 sessions, take the most common [rule selection](rule_selection.md) from the last 21 completed closes. Each vote uses its own trailing 252 sessions, so both endpoints move. Break ties with the most recent vote among tied leaders. Use the winning rule's current holding at the next open. The comparison starts after all 21 votes exist and includes only complete holding periods on matching dates.

| History | Per fill | vs latest vote | vs SPY | vs QQQ | vs SPY excluding best year | vs QQQ excluding best year |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2008 to 2016 | 0.10% | +8.11% | +51.07% | +0.90% | -11.11% | -40.19% |
| 2008 to 2016 | 0.30% | +9.60% | +44.24% | -2.37% | -16.55% | -43.42% |
| 2018 to 2026 | 0.10% | +7.90% | +43.22% | +8.11% | +14.14% | -10.52% |
| 2018 to 2026 | 0.30% | +4.69% | +33.39% | -0.34% | +6.31% | -16.55% |

Cells show median cumulative relative wealth change across 21 overlapping start schedules. For each exclusion remove the strongest calendar year of log relative performance separately for each schedule and benchmark, leaving all later choices intact.

At 0.10% per fill, all 21 schedules beat SPY in each history. Against QQQ, 11 won in the earlier history and 15 in the newer one. Removing the best year left zero and one respectively. These are exploratory results after repeated use of the histories. The current QQQ choice shares the already registered forecast and supplies no independent forward evidence. No paper rules changed.

Run python -m analysis.selector_votes with the local archives.
