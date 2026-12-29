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

### Can later entry help the two multi-buyer stocks?

Run `python -m analysis.cluster_hours` to compare CLNE and FMAO with
contemporaneous SPY quotes for December 11–24, 2026. Each check takes
the latest consolidated quote strictly before the indicated Eastern time,
within 15 seconds. The existing screen requires valid two-sided prices and
sizes, a spread of at most 15 basis points and alignment with SPY.

| Time ET | Checks | No usable recent quote | Spread too wide | Passed |
| --- | ---: | ---: | ---: | ---: |
| 09:35 | 20 | 10 | 10 | 0 |
| 10:30 | 20 | 15 | 5 | 0 |

The same two stocks appear on ten days, including days before the
registration. This exploratory replay only measures quote availability
at two instants. It cannot establish whether orders would have filled at
other times. Retain the execution checks and keep the five-session
comparison separate from paper returns.

### Should insider signals avoid overnight exposure?

Run `python -m analysis.insider_overnight` with the archived SEC study.
Enter on the first SPY session strictly after filing. Compare continuous
holding, buying each open and selling each close, and holding only from
each close to the next open inside the same window. Assume zero interest
on cash. Charge stocks 10 bp per side and compare to gross continuous
SPY. Equal-weight unique symbols within entry dates, then average dates.
The script also reports daytime performance against gross daytime SPY.

| Filing period | Sessions | Continuous vs SPY | Daytime vs SPY | Overnight vs SPY |
| --- | ---: | ---: | ---: | ---: |
| 2023 | 5 | −0.315 pp | −1.693 pp | −0.933 pp |
| 2023 | 20 | +0.275 pp | −5.161 pp | −4.420 pp |
| 2024–Sep 2026 | 5 | +0.114 pp | −1.818 pp | +1.745 pp |
| 2024–Sep 2026 | 20 | −1.474 pp | −6.314 pp | −1.878 pp |


The complete-price sample retained 39 symbol-date pairs across 35 dates
from 42 earlier filings and 117 pairs across 97 dates from 126 later
filings. Missing prices and repeated exposures limit generalization.

The later five-session overnight result won on 45 of 97 dates with a
median gap of −0.133 pp. HCWB on May 12, 2025 contributed a +229.746 pp
gap. The archived adjusted price jumped from 31.26 at the first close
to 90 at the next open. Excluding the five strongest dates changed the
mean to −0.952 pp. These are retrospective averages across overlapping
windows, without quote or fill verification. Keep both timing variants
out of paper execution.

### Screening large pre-filing moves

Run `python -m analysis.insider_jump`. Skip stocks with any absolute
close-to-close move of at least 10% in the 20 intervals ending strictly
before filing, or without all 21 closes. Leave skipped dollars in gross
SPY. Keep the same complete-price and entry-date weighting as the
overnight study. Charge stocks 10 bp per side. Compare with scaling
every stock by the average stock allocation retained across dates
(65.71% earlier and 52.23% later). This matched exposure uses hindsight
and serves only as a diagnostic.

Mean gaps against SPY in percentage points, with the average gap on
each rule's worst tenth of entry dates in parentheses, rounded up to
four earlier dates and ten later dates.

| Filing period | Sessions | Original | Screen | Uniform reduction |
| --- | ---: | ---: | ---: | ---: |
| 2023 | 5 | −0.315 (−8.539) | −1.134 (−6.681) | −0.207 (−5.612) |
| 2023 | 20 | +0.275 (−14.631) | −0.606 (−9.863) | +0.180 (−9.615) |
| 2024–Sep 2026 | 5 | +0.114 (−8.645) | −0.203 (−5.672) | +0.060 (−4.515) |
| 2024–Sep 2026 | 20 | −1.474 (−20.657) | −0.719 (−11.286) | −0.770 (−10.790) |

Uniform reduction had a better worst-tenth average across all four
comparisons, also at 30 bp. The screen improved the later 20-session
mean by only 0.051 points relative to scaling. It also excluded 11 of
117 later symbol-date pairs for missing pre-filing prices. This
exploratory evidence does not justify adding a jump screen.
