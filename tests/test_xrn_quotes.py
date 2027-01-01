from unittest import TestCase
from analysis.xrn_quotes import ENTRY, EXIT, SYMBOLS, measure


def quotes(when):
    return {s: dict(time=when.isoformat(), bid=99.99, ask=100.01) for s in SYMBOLS}


class XrnTests(TestCase):
    def test_spread_reverses_midpoint_win(self):
        a, b = quotes(ENTRY), quotes(EXIT)
        a["XRN"].update(bid=99, ask=101)
        b["XRN"].update(bid=100, ask=102)
        result = measure(a, b)
        self.assertGreater(result["midpoint"]["XRN"], 0)
        self.assertLess(result["excess"]["SPY"], 0)
        self.assertFalse(result["passed"])

    def test_both_controls_and_screen(self):
        a, b = quotes(ENTRY), quotes(EXIT)
        b["XRN"].update(bid=103, ask=103.01)
        self.assertTrue(measure(a,b)["passed"])
        b["XLRE"].update(bid=104, ask=104.01)
        self.assertFalse(measure(a,b)["passed"])
        b["XLRE"] = dict(error="unavailable")
        self.assertEqual(measure(a,b)["status"], "missing")

    def test_archive_boundary_and_observation(self):
        from datetime import timedelta
        from finance_ai.xrn_report import validate
        now = ENTRY + timedelta(minutes=16)
        data = dict(when=ENTRY.isoformat(), observed=now.isoformat(), feed="sip",
                    quotes=quotes(ENTRY - timedelta(seconds=15)))
        self.assertEqual(validate(data, ENTRY, now), data["quotes"])
        for bad in (dict(quotes=quotes(ENTRY)), dict(feed="iex"),
                    dict(quotes=quotes(ENTRY - timedelta(seconds=16))),
                    dict(observed=ENTRY.isoformat())):
            with self.assertRaises(ValueError):
                validate(dict(data, **bad), ENTRY, now)
