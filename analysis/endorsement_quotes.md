# Explicit stock endorsements versus SPY and sector funds

Study window starts December 29, 2026 at 10:20 UTC and stops accepting reports January 28, 2027 at 20:44:55 UTC. The hypothesis is that explicitly supportive stock headlines precede positive returns relative to both benchmarks. No orders are submitted.

The inputs are the local secondary news archive and the independent statement search experiment during its shorter collection window. Require a named covered official, explicit stock or share wording, an HTTPS source and a receipt within 15 minutes of publication. Use the pair completion time for independent searches. The first sample lacks full evidence and is excluded. The wording filter cannot authenticate a statement or establish ownership.

Use the first eligible receipt per symbol per target session. Save the headline and decision locally before the later of 9:35 am Eastern and 15 minutes after receipt. Move to the next session if there is no time before the scheduled end. Count missed registrations separately. Quote comparisons use the existing fixed sector mapping in praise_forward and exit five seconds before the close. Each position buys at the ask, sells at the bid and pays 10 basis points per fill. Missing or invalid quotes remain unmeasured.

Run python -m analysis.endorsement_quotes --watch with the local paper environment. It checks every two minutes while the machine is awake. The local watchdog checks both collectors after sign-in during their study windows. A delayed source with an earlier timestamp counts as a conflict. The registered decision stays fixed and still requires its original evidence. Market and sector comparisons share an underlying stock and cannot be counted as independent tests.
