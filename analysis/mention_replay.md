# Do first moves after company mentions continue?

Across December 14?28, 2026, the average signed 30-minute move against
SPY was negative in both groups before modeled costs. Keep this signal
out of paper orders. A negative average alone does not justify reversing it.

| Delay after update | Tag group | Days | Complete pairs | Incomplete | Positive days before costs | Gross pp | 2 bp per fill | 5 bp per fill |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 minute | Outside watchlist tags | 9 | 24 | 0 | 4 | -0.0323 | -0.1123 | -0.2323 |
| 1 minute | Direct | 10 | 97 | 2 | 3 | -0.0128 | -0.0928 | -0.2128 |
| 5 minutes | Outside watchlist tags | 9 | 24 | 0 | 4 | -0.0223 | -0.1023 | -0.2223 |
| 5 minutes | Direct | 10 | 97 | 2 | 5 | -0.0201 | -0.1001 | -0.2201 |

Run python -m analysis.mention_replay with the local research environment.
The broad vendor archive provides revised versions and no receipt history.
Use the last update plus the stated delay as a proxy, allowing at most
15 minutes from creation. Use only the first eligible single-company match
per symbol, group and regular session. The two delays reuse the same history.

From the next full minute, take the sign of the first five minutes of
stock return minus SPY return. Allow one minute before measuring the
next 30 minutes in that direction using adjusted SIP minute opens.
Require all 37 bars for both instruments. Average within each day, then
weight qualifying days equally. Costs assume four fills for equal dollar
stock and SPY legs, in percentage points of one leg. This hypothetical
spread omits borrow constraints and financing. It is not portfolio P&L.
The separate December 29 study uses actual local receipts.
