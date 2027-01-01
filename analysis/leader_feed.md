# Cross-feed check before December 29 paper entry

Recomputed the registered momentum selection from adjusted daily closes for the same eight funds over exactly 126 trading intervals. A missing close anywhere in the 127 dates excludes that comparison. The reference is the archived consolidated history through December 28, 2026. Both comparison histories were retrieved before the December 29 open via Alpaca.

| Feed | Complete 2026 dates | Selection changes | Largest change in top-two lead (pp) |
|---|---:|---:|---:|
| Refetched consolidated SIP | 248 | 0 | 0.000 |
| IEX | 248 | 0 | 0.316 |

The reference selected DBC on 139 dates. The two leading returns were within one percentage point on 26 dates, with a minimum gap of 0.096 percentage points. Neither feed changed the selection on those dates.

On December 28 the consolidated DBC return was 8.925% versus 0.247% for SPY. IEX showed 8.964% versus 0.273%. Both indicated DBC. The paper trial retains its registered consolidated history.

These rolling windows overlap. IEX trades contribute to consolidated prices and both sources come through one vendor. Adjustments can include later revisions. This checks input sensitivity only. It establishes neither a historical real-time decision record nor a return advantage. Run python -m analysis.leader_feed to replay using the local archives.
