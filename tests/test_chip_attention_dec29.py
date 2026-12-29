from unittest import TestCase
from analysis.chip_attention_dec29 import CALL, PIN, load, outcome, parse_timestamp


class AttentionForecast(TestCase):
    def test_delay_pin_and_direction(self):
        call = load(CALL)
        bars = {s:[dict(t="2026-12-29T05:00Z",o=100,c=c)] for s,c in (("SPY",100),("SOXX",98))}
        record = dict(pin=PIN,checked="2026-12-29T21:16Z",bars=bars)
        now = parse_timestamp(record["checked"])
        self.assertTrue(outcome(record,call,now)["above"])
        bars["SOXX"][0]["c"] = 101
        self.assertFalse(outcome(record,call,now)["above"])
        with self.assertRaises(ValueError):
            outcome(record,dict(call,median_pp=0),now)
        with self.assertRaises(ValueError):
            outcome(dict(record,checked="2026-12-29T21:15Z"),call,now)
