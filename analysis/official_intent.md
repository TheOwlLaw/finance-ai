# Does a more targeted search surface direct recommendations?

On December 29, 2026, three Google News RSS searches requested a 30-day window. Results below count the selected rows after the existing adapter limit of 75 per search. The broad search hit that ceiling.

| Search | Results | Distinct headline keys | Direct calls to buy | Government proposal wording |
|---|---:|---:|---:|---:|
| Official and buy phrases | 15 | 15 | 0 | 0 |
| Trump in title with buy and stock | 75 | 59 | 0 | 1 |
| Trump in title with government stake language | 46 | 39 | 0 | 1 |
| Combined | 136 | 110 | 0 | 1 |

Six results across the last two searches shared a single December 2 headline about a proposed government purchase of NVIDIA stock. No matching proposal URL appeared in the local trader archive at review. This observation establishes neither an executed transaction nor a personal recommendation. No one could have used our December 29 retrieval to enter on December 2.

The audit groups normalized text before the first spaced hyphen. This can merge distinct subtitles or miss paraphrases. Conflicting labels within a group are ambiguous. The proposal wording was chosen after inspecting results, so its coverage requires a separate prospective test. Zero direct matches does not establish that no recommendations occurred. Keep these searches out of the order path.

Run python -m analysis.official_intent to replay the local snapshot. Without a snapshot the script makes a new search and results will vary. The comparison to the trader database always reads its current state.
