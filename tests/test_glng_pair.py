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
