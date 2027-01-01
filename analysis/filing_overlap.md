# December 28 Form 4 review

Three types of apparent insider clusters required different treatment.

* TRBG reports 000121390026133103 and 000121390026133104 both identify
  Anglo Turbo, Limited Partnership as the direct holder. Both report
  3,000 shares at $2.94 on December 24 and the same ending balance.
  Count one $8,820 transaction in this review.
* CLDI reports 000149315226058526, 000149315226058528 and 000149315226058530
  have different quantities. Their footnotes identify one private
  placement closed December 23. The three purchases total 1,000,000
  shares at $0.95. Keep this financing separate from open-market demand.
* FCHL reports 000149315226058540 and 000149315226058542 share reporting
  owner 0002097121. Different transactions by one person provide one
  owner observation.

Run python -m analysis.filing_overlap 2026-12-28 after collecting the
daily index, 8-K metadata and ownership reports. The shared ownership
warning matches issuer, date, security, shares and price across reports.
It flags the TRBG case. It cannot identify coordinated financing or
prove beneficial ownership. Check the linked transaction notes before
combining reports. These observations were made during partial intake
and did not change the registered trading rules.
