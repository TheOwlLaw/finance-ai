from pathlib import Path
from unittest import TestCase

from finance_ai.intelligence import CompanyAssetIntelligence
from finance_ai.research import ConservativeEventClassifier
from finance_ai.timeutils import utc_now


class ExportAction(TestCase):
    def test_direction_requires_undisputed_restriction(self):
        graph = CompanyAssetIntelligence.from_json(Path("config/company_intelligence.json"))
        def impacts(title, summary=""):
            return {i.symbol:i for i in graph.analyze(title, summary, utc_now())
                    if i.mechanism == "semiconductor_export_restriction"}
        enacted = impacts("Chip export controls take effect immediately")
        self.assertEqual(enacted["AMD"].direction, "negative")
        self.assertIn("second_order", {i.effect_type for i in enacted.values()})
        for title in ("President won't sign chip export control bill",
                      "President won\u2019t sign chip export control bill",
                      "President vetoes semiconductor export restrictions",
                      "Chip export controls remain unsigned"):
            result = impacts(title)
            self.assertEqual(result.keys(), enacted.keys())
            self.assertEqual({i.direction for i in result.values()}, {"mixed"})
        self.assertEqual(impacts("Chip export controls", "Will not impose controls")["AMD"].direction, "mixed")
        labels = ConservativeEventClassifier._directional_labels
        self.assertFalse(labels("Unexpected veto of approved semiconductor export restrictions", ["AMD"], None))
        self.assertTrue(labels("semiconductor export restrictions effective immediately", ["AMD"], None))
