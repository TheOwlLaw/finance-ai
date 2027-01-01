from unittest import TestCase

from analysis import glng_pair as study


class PairTests(TestCase):
    def test_registration(self):
        reg = study.load(study.Path(study.__file__).with_name("glng_pair_registration.json"))
        self.assertEqual(study.digest(reg), study.PIN)
        self.assertIs(reg["plan"]["orders"], False)
        self.assertLess(study.parse_timestamp(reg["observed"]),
                        study.parse_timestamp("2026-12-24T14:30:00Z"))
        self.assertEqual(reg["plan"]["funds"], study.FUNDS)
        self.assertEqual(len(reg["calendar"]), 5)

    def test_small_gain_fails_stress(self):
        prices = {s: {0: {"o": 100}, 4: {"c": 100}} for s in study.FUNDS}
        prices["GLNG"][4]["c"] = 100.5
        result = study.score([0, 4], prices, 10)
        for symbol in ("SPY", "XLE"):
            self.assertGreater(result["excess"][symbol], 0)
            self.assertLess(result["stress_excess"][symbol], 0)

    def test_report_splits_relative_return_by_session(self):
        from finance_ai.glng_report import rows
        from finance_ai.dal_report import session_parts
        prices = {s: {0: {"o":100, "c":100}, 1: {"o":100, "c":100}} for s in study.FUNDS}
        prices["GLNG"][0]["c"] = 103
        prices["GLNG"][1].update(o=102,c=102)
        result = study.score([0,1],prices,10)
        result["session_parts"] = {s:session_parts([0,1],prices[s],10) for s in study.FUNDS}
        spy, energy = rows(result)
        self.assertEqual((spy["Benchmark"],energy["Benchmark"]), ("SPY","XLE"))
        self.assertEqual(spy["Market hours"], "+2.99 pp")
        self.assertEqual(spy["Overnight"], "-1.00 pp")
        self.assertEqual(spy["GLNG lead"], "+2.00 pp")
