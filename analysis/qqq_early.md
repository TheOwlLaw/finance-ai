# Does QQQ weakness at 07:35 Eastern persist after the open?

On December 29, 2026 QQQ trailed SPY by 0.181 to 0.199 percentage points across the observed bid and ask ranges. The 0.18 point threshold below was chosen after seeing that observation. The current session is excluded from the replay.

| Premarket QQQ relative to SPY | Sessions | QQQ wins after entry | Mean gap (pp) | Median gap (pp) |
| --- | ---: | ---: | ---: | ---: |
| Behind | 122 | 67 | +0.001 | +0.030 |
| Ahead | 119 | 72 | +0.045 | +0.074 |
| Behind by at least 0.18 pp | 71 | 35 | -0.049 | -0.003 |
| Same threshold through June | 23 | 10 | -0.084 | -0.028 |
| Same threshold from July | 48 | 25 | -0.032 | +0.024 |

The threshold group is a subset of the first row. Its median changed sign between halves and its win count was close to evenly split. This provides little support for changing the registered 21-session QQQ prediction based on one morning.

Run python -m analysis.qqq_early with configured paper data access. The local archive contains selected adjusted SIP minute bars. Of 247 sessions from January 5 through December 28, six lacked a paired premarket signal. Use the prior session's final minute close and the close of the minute starting 07:34 Eastern. Measure QQQ minus SPY from the 09:35 minute open through the scheduled final minute close, with 0.10% cost per side on both funds.

Minute trades approximate the timing of the quote comparison. They can be asynchronous and omit actual spreads, the five-second offset from the prior close and fill delays. The regular-session outcome measures a single day and cannot validate the full forecast horizon.
