# SEC outlook changes versus SPY

Prospective observation for 21 sessions from December 29, 2026 through January 28, 2027. The hypothesis is that raised outlooks precede positive intraday relative returns and lowered outlooks precede negative ones. This is a research comparison with no orders.

Use both local filing databases. For each session, require original Item 2.02 Form 8-K filings dated on the previous or current trading date, with parent document received by 9:25 am Eastern. Use untruncated exhibits observed after the previous 9:25 am cutoff through the current cutoff. Ignore later claims. Exclude symbols with conflicting directions, earlier matching evidence within the filing-date sample, or only reaffirmations. The symbol is counted once per session. This rule cannot detect a correction outside the captured exhibits.

Save the selection between 9:25 and 9:37 am Eastern, before the simulated entry. A missing registration is a missed session. An empty registration means no qualifying evidence. Assess from 9:37 until five seconds before the scheduled close using delayed SIP quotes. Gross differences compare midpoint returns with SPY. Long-only differences pay the spread plus 10 basis points per fill against midpoint SPY. A negative result for lowered outlooks is not an executable short profit. Invalid or unavailable prices leave results unmeasured.

Run python -m analysis.sec_guidance_forward --watch with the local paper credentials. The process must be running to register a session. It retries scoring saved registrations after the data delay. Local archives under research_runs/sec-guidance-forward-v1 contain the calendar, selections, quote evidence and separate results.

The Corporate filings page lists scheduled, missed, empty and measured sessions separately. It verifies each saved outcome against its registration and replays quotes before display. The local Windows sign-in watchdog checks for a missing guidance worker through January 29 UTC. The PC needs to be awake and signed in during registration. No missed forecast is reconstructed.
