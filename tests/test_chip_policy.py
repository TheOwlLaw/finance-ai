import unittest
from analysis.chip_policy import QUERY, classify, screen


class ChipPolicy(unittest.TestCase):
    def test_requires_company_and_policy_in_headline(self):
        for title in ("Chip export ban - Nvidia", "Nvidia exports rise - ABC",
                      "Will Nvidia face export controls? - ABC"):
            self.assertIsNone(classify(title))

    def test_fresh_distinct_sources(self):
        report = dict(query=QUERY, observed="2026-12-22T15:00:00+00:00", review=[])
        def add(title, hour):
            report["review"].append(dict(**classify(title), url=str(len(report["review"])),
                published=f"Tue, 22 Dec 2026 {hour}:00:00 GMT" if hour else None))
        add("Nvidia export controls - One", "09")
        add("Nvidia export controls - Two", "11")
        add("Nvidia export bill - One", "12")
        for hour in ("08", "16", None):
            add("Nvidia export restrictions - Three", hour)
        self.assertFalse(screen(report)["NVDA"]["review"])
        add("Nvidia export restrictions - Three", "15")
        self.assertTrue(screen(report)["NVDA"]["review"])
        self.assertFalse(screen(report)["AMD"]["review"])
