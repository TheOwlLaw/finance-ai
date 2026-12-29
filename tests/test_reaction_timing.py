from datetime import datetime, timedelta, timezone
from unittest import TestCase
from unittest.mock import Mock, patch
from finance_ai.service import ObserverService


class ReactionTiming(TestCase):
    def capture(self, observed, baseline, request=0, completed=1):
        due = datetime(2026,12,29,16,tzinfo=timezone.utc)
        def at(seconds):
            return due+timedelta(seconds=seconds)
        db,market = Mock(),Mock()
        db.due_reactions.return_value = [dict(id=7,event_id=1,symbol="ABC",horizon_seconds=60,
                                              due_at=due.isoformat(),attempts=0)]
        db.reaction_context.return_value = [dict(symbol="ABC",horizon_seconds=-1,
                                                  observed_at=at(baseline).isoformat())]
        db.impact_range.return_value = (0,.01)
        market.latest_trade.return_value = (100,at(observed))
        service = ObserverService(db,[],Mock(),market)
        with patch("finance_ai.service.utc_now",side_effect=[at(request),at(completed)]), patch(
                "finance_ai.service.assess_market_reaction"):
            service.capture_due_reactions(now=due)
        return db

    def test_reject_stale_repeated_reversed_and_future(self):
        for t,b in [(-1,-60),(0,0),(0,1),(2,-60)]:
            db = self.capture(t,b)
            db.store_reaction.assert_not_called()
            self.assertFalse(db.fail_reaction.call_args.kwargs["permanent"])

    def test_allow_exact_horizon_after_baseline(self):
        db = self.capture(0,-1)
        db.store_reaction.assert_called_once()
        db.fail_reaction.assert_not_called()

    def test_expiry_in_queue_or_during_call(self):
        for start in (0,121):
            db = self.capture(0,-1,start,122)
            db.store_reaction.assert_not_called()
            self.assertTrue(db.fail_reaction.call_args.kwargs["permanent"])
