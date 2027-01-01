from pathlib import Path
from unittest import TestCase
from finance_ai.mapping import DeterministicMapper
from finance_ai.providers.official import event_category
from finance_ai.research import ConservativeEventClassifier


class UtilityRates(TestCase):
    mapper = DeterministicMapper.from_json(Path(__file__).resolve().parents[1]/"config/event_mappings.json")

    def check(self, title, summary, expected):
        self.assertEqual(event_category(title, summary) == "trade_tariffs", expected)
        for items in (self.mapper.map(title, summary), self.mapper.matching_rules(title, summary)):
            self.assertEqual(any(x.category == "trade_tariffs" for x in items), expected)

    def test_local_rates(self):
        for title in ("electricity tariff proposals", "EDAM tariff filings",
                      "utility commission approves tariff on data centers",
                      "regulators adopt large load tariff", "water tariffs increased"):
            self.check(title, "", False)
            self.assertEqual(ConservativeEventClassifier._directional_labels(
                title.lower(), ["ABC"], "explicit_company_mention"), {})

    def test_mixed_reports(self):
        for detail in ("import duty announced", "export restrictions", "new tariffs on steel"):
            self.check("Electricity tariffs rise", detail, True)
        self.check("Electricity tariffs on imports from Canada", "", True)
        self.assertEqual(event_category("Water tariff", "OFAC sanctions"), "sanctions")
