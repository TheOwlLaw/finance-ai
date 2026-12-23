# How long did an acceptable opening quote last?

On December 14–18, 2026, waiting for a narrower spread sometimes improved
the quoted entry price relative to SPY and sometimes made it worse. The
five mornings give little support for changing the entry rules.

| Selection | Passed at 9:35 ET | Passed by 9:44 | Passed again one minute after first pass | Passed with all controls by 9:44 |
| --- | ---: | ---: | ---: | ---: |
| DAL | 3/5 | 5/5 | 3/5 | 5/5 |
| DRI | 0/5 | 2/5 | 0/2 | 0/5 |
| CLNE + FMAO | 0/5 | 0/5 | No entry | 0/5 |

DAL first qualified late on December 16 and 17. Its ask moved 20.18 basis
points more than SPY on the 16th and 18.87 less on the 17th. DRI's delayed
asks improved by 45.40 and 26.05 basis points relative to SPY, but both
failed the next screen. Quotes between observations are unknown.

Run `python -m analysis.filing_delay` with the project installed and the 50
local filing quote snapshots available. The replay checks each minute from
9:35 through 9:44 Eastern. Every stock and SPY must pass the 15 basis point
spread limit and the existing timestamp checks. The last column additionally
requires the original comparison instruments. The replay takes the first
pass even if a later minute looks better. The next check measures persistence
and never changes the first choice.

Positive drift means the stock ask rose more than SPY's ask, increasing
relative entry cost. The baseline can include wide spreads. Missing quotes
leave the corresponding price change unknown. These are exploratory
observations from before the filing trial, with no assumed fills or returns.
