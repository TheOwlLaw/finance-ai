from pathlib import Path
import unittest

from finance_ai.mapping import DeterministicMapper


class SanctionsMapping(unittest.TestCase):
    def setUp(self):
        self.mapper = DeterministicMapper.from_json(Path(__file__).resolve().parents[1] / "config/event_mappings.json")

    def check(self, title, summary, expected):
        for items in (self.mapper.map(title, summary), self.mapper.matching_rules(title, summary)):
            self.assertEqual(any(item.category == "sanctions" for item in items), expected)

    def test_procedural_penalties(self):
        for title in ("Attorney faces sanctions for citing invented cases",
                      "Judge grants motion for sanctions", "Rule 11 sanctions imposed",
                      "Lawyers fail to pay AI-related sanctions"):
            self.check(title, "", False)

    def test_economic_and_mixed_context(self):
        self.check("Court hears challenge to Iranian sanctions", "", True)
        self.check("Motion for sanctions against Russia", "", True)
        self.check("Attorney faces sanctions", "OFAC announces new designations", True)
        self.check("Judge grants motion for sanctions", "US sanctions remain in effect", True)
