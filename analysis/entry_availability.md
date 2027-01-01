# Entry checks during provider pauses

The December 29 worker logged 81 completed premarket checks from 07:08
through 09:04 UTC. Of these, 73 had healthy providers, an unfrozen
execution flag and an OK paper result. Use the same 106 ten-minute
windows spaced one minute apart and retain empty windows when filtering.

Crossing these windows with ten archived DBC and SPY IEX sessions from
December 14 through December 28 gave 1,060 combinations. The screening
reserves five seconds before the cutoff and for quote aging.

| Checks | First pair passed | Pair passed on retry | Median wait | Longest wait |
| --- | ---: | ---: | ---: | ---: |
| All | 1045 | 15 | 45 s | 145 s |
| Healthy | 1045 | 15 | 46 s | 272 s |

After the first passing pair, retrying SPY alone was necessary in nine
healthy combinations with a five-second lag, one with a 30-second lag
and none with a 90-second lag. All found an eligible control quote.
The extra checks assume no new freeze during the lag.

Windows overlap and reuse historical quotes. Market-open workload, sleep,
provider outages, quote changes and broker fills can differ. This measures
quote availability only. The screen has no effect on execution safeguards.

With the same local session and archived quotes, run
`python -m analysis.entry_cadence --healthy --include-dec28 --through 2026-12-29T09:04:21.563651+00:00`.
Omit `--healthy` for the unfiltered comparison.
