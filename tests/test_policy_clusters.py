from unittest import TestCase

from analysis.policy_clusters import clusters, topic


class PolicyTests(TestCase):
    def test_speculation(self):
        for title in ["Trump signs petition against farm bill", "Trump set to sign farm bill", "Trump signs farm bill?",
                      "China working with US to extend trade truce",
                      "Trump signs farm bill if Senate agrees"]:
            self.assertIsNone(topic(title))

    def test_first_receipt_anchors_window(self):
        def row(url, day, hour, source=None):
            stamp = f"2026-12-{day}T{hour}:00:00Z"
            return url, "Trump signs sweeping farm bill", stamp, source or stamp
        groups = clusters([row("a", 22, 12), row("a", 22, 13), row("b", 23, 11),
                           row("c", 23, 12), row("d", 23, 13, "2026-12-22T12:00:00Z")])
        self.assertEqual([g["reports"] for g in groups], [2, 1])

    def test_alternate_wording(self):
        for title in ["Trump announces China trade truce extension",
                      "The US and China have agreed to extend their trade truce"]:
            self.assertEqual(topic(title), "china_truce_extended")


class ForecastTests(TestCase):
    def test_hurdle_and_date(self):
        from analysis.truce_forecast import score
        def bars(close):
            return [dict(t="2026-12-24T05:00:00Z", o=100, c=close)]
        for close, beat in [(100, False), (100.1, False), (100.2, True)]:
            self.assertEqual(score(dict(FXI=bars(close), SPY=bars(100)))["beat"], beat)
        with self.assertRaises(ValueError):
            score(dict(FXI=[], SPY=bars(100)))
