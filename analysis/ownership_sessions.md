# December 28 holiday filing audit

Among 409 verified Form 4 reports, 11 additional reports had qualifying
purchase rows when the date window used the filing session and two prior
US sessions (December 23, 24 and 28). The original three-calendar-day
lookback started on December 25. Neither rule changes the earliest
possible observation time. Do not simulate orders on the purchase date.

The [MITT filing](https://www.sec.gov/Archives/edgar/data/1514281/000162828026081305/0001628280-26-081305-index.htm)
reported 183,000 shares at an average $4.332, a 109.8% increase in
direct holdings. The 09:35 Eastern SIP spreads on December 21, 22, 23,
24 and 28 were 99.75, 120.92, 48.43, 71.17 and 209.06 basis points.
All exceeded the 15 basis point limit.

Two CLDI reports mention financing, two TPYTX reports lack a verified
ticker mapping, QNBC mentions plan acquisitions and TSM reports currency
translation. Additional rows came from DCM, CELZ and two OWLS reports.
Footnote labels apply to the filing and may cover multiple dates.
The US calendar may differ from the market where a purchase occurred.
The result measures coverage only. No prediction advantage is established.

Run python -m analysis.ownership_sessions 2026-12-28 after intake and
index recovery. The paper trial and original calendar rule are unchanged.
