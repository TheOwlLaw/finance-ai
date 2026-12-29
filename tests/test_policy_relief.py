from unittest import TestCase
from finance_ai.research import ConservativeEventClassifier, DecisionLabel


class ReliefTests(TestCase):
    def test_relief_or_mixed_action_withholds_direction(self):
        for title in ("lifts tariffs on imports", "sanctions relief on syria",
                      "tariff refunds approved", "export restrictions were suspended",
                      "removal of sanctions", "reduces tariffs and imposes new sanctions"):
            with self.subTest(title=title):
                self.assertEqual(ConservativeEventClassifier._directional_labels(
                    title, ["ABC"], "trade_tariffs"), {})

    def test_restrictions_without_relief_retain_direction(self):
        for title in ("increases sanctions", "imposes tariffs", "issues export restrictions",
                      "removes a director. imposes sanctions"):
            self.assertEqual(ConservativeEventClassifier._directional_labels(
                title, ["ABC"], "trade_tariffs"), {"ABC":DecisionLabel.SHORT_CANDIDATE})
