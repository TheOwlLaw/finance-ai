from pathlib import Path
from unittest import TestCase

from finance_ai.intelligence import CompanyAssetIntelligence
from finance_ai.timeutils import utc_now


class RetailImports(TestCase):
    def test_tariff_scope_and_action(self):
        graph = CompanyAssetIntelligence.from_json(Path("config/company_intelligence.json"))
        def mapped(title):
            return [(i.symbol, i.direction) for i in graph.analyze(title, "", utc_now())
                    if i.mechanism == "tariff_import_cost"]
        for title in ("China to adjust import tariff rates",
                      "US watchdog urges new tariff on lamb",
                      "US imposes new tariff on coal",
                      "US imposes blanket tariff on steel",
                      "US imposes tariffs on all imports of coal",
                      "US imposes blanket tariff?",
                      "US imposes tariff on coal, Walmart shares rise",
                      "Canada imposes new tariff on all imports",
                      "US imposes new tariff on drones. Walmart sells electronics",
                      "US imposes blanket tariff except on consumer goods",
                      "US cuts import duty on all imports",
                      "What if Trump imposes a new tariff on all imports?"):
            self.assertFalse(mapped(title), title)
        for title in ("U.S. imposes a 10% tariff on all imports",
                      "United States raises import duties on most imported goods",
                      "Trump imposed new import tariffs on Walmart merchandise",
                      "White House implements universal tariff"):
            self.assertEqual(mapped(title), [("WMT","negative")], title)
