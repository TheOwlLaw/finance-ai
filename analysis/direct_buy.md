# Direct stock recommendations

This separate, read-only test accepts reports published from December 29, 2026 at 10:40 UTC until January 28, 2027 at 20:44:55 UTC. It asks whether explicit calls to buy a named company's stock beat SPY and the paired sector fund through the close after spreads and 10 basis points per fill.

The broad endorsement rule misses some recommendations and can include ambiguous trailing clauses. This study requires a complete single-issuer recommendation with an attributed speaker. Examples include "recommends buying" and "says investors should buy". Secondary headlines can be wrong. A title and an HTTPS link cannot authenticate the speaker or verify a purchase.

Use the [endorsement study](endorsement_quotes.md) receipt, registration, quote and scoring rules. Keep separate calls and results in research_runs/direct-buy-v1. Some headlines qualify for both studies. Do not pool them or interpret a difference in averages as a causal effect. No qualifying headline appeared in the local trader archive at setup. Sparse coverage may leave this test inconclusive.

The existing endorsement watcher runs both studies. Results appear under Public official trades in the local dashboard.
