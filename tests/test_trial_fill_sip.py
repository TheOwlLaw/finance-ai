from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
from finance_ai.trial_fill_sip import compare, DELAY, parse_timestamp


class FillReference(TestCase):
    def test_delay_sign_and_cache_binding(self):
        at = parse_timestamp("2026-12-28T14:37:00Z")
        market = Mock(feed="sip")
        quote = dict(t="2026-12-28T14:36:59Z",bp=99.99,ap=100.01,bs=2,**{"as":2})
        market._get.return_value = dict(quotes=[quote])
        orders = [dict(status="filled",filled_at=at.isoformat(),symbol="DBC",side=side,
                       filled_avg_price=100.02,execution_session="2026-12-28",leg="strategy",
                       client_order_id=side) for side in ("buy","sell")]
        snap = dict(plan=dict(max_quote_age_seconds=15,max_spread_bps=15,max_mark_skew_seconds=10),
                    orders=orders+[dict(status="partially_filled")])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(len(compare(root,snap,at,market)),2)
            market._get.assert_not_called()
            rows = compare(root,snap,at+DELAY,market)
            self.assertEqual([r["vs SIP bid/ask (bp)"] for r in rows],[1,-3])
            self.assertEqual(compare(root,snap,at+DELAY),rows)
            orders[0]["filled_avg_price"] = 101
            self.assertNotIn("vs SIP midpoint (bp)",compare(root,snap,at+DELAY)[0])
            quote["t"] = at.isoformat()
            self.assertEqual(compare(root,snap,at+DELAY,market)[0]["Status"],"No eligible quote")
