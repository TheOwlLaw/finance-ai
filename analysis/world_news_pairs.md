# World news search coverage

From December 29 at 05:40 UTC to December 30 at 05:40 UTC, compare
144 ten-minute intervals with alternating request order. Use the same
world-news query and existing RSS ranking and cap. Add when:1h to one
arm only. The initial exploratory request is excluded.

Only headlines published by the paired start time and no more than
900 seconds old at actual receipt qualify. Exclude pairs with failed
requests, duration above 60 seconds or a finish outside the slot.
Intervals without a saved pair are missed. Never reconstruct them.

Count distinct headline hashes after normalizing case and whitespace.
One title seen in both arms in different slots counts as shared. Two
publishers covering one event may have different titles. This measures
feed coverage, not unique market events, tradable signals or profit.
Do not promote the alternative solely on an increase in headline count.

Use python -m analysis.world_news_pairs --watch for collection and
the World news panel on the Paper trial page for closed-slot counts.
The comparison makes no trades or changes to production search settings.
