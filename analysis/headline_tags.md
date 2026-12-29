# Company mentions beyond ticker tags

The December 28 08:00 UTC to December 29 08:00 UTC broad-feed audit
found 453 unique articles and 19 company/article pairs matching 21
company-name patterns. Sixteen had the matching ticker. Three had no
watchlist tag at all. The subjects included an analyst rating (DIS),
an acquisition proposal (UNH) and a product using Nvidia technology (NVDA).
The last example illustrates why a mention alone cannot establish relevance.
Run python -m analysis.headline_tags for a retrospective check. Vendor
revisions can change the result. This sample cannot measure trading returns.

## December 29 prospective check

Run python -m analysis.headline_watch from the repository with src on
PYTHONPATH. The process samples the latest 50 unfiltered stories roughly
once per minute until 21:00 UTC. Local storage keeps first receipt times,
IDs, company matches and tag categories without headline text.
A lack of overlap between requests can indicate missed stories. Unseen
versions and gaps during sleep cannot be reconstructed.

For the primary comparison use only category outside, timely first receipts,
and the first eligible observation per company. Exclude articles with
multiple matched companies. Use receipts during regular hours with 37
full minutes remaining after rounding up to the next minute. Follow
analysis.news_continuation for the five-minute direction versus SPY and
the subsequent 30-minute relative return signed by that direction.
Report direct matches separately with the same filters. No assumed fills,
no backdating to publication and no changes to the paper trial.
