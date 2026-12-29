from unittest import TestCase
from finance_ai.models import Event, Exposure, SourceAuthority, DecisionLabel
from finance_ai.research import ConservativeEventClassifier, ResearchPolicy, retrospective
from finance_ai.timeutils import utc_now


class RecapTests(TestCase):
    def test_editorial_labels(self):
        for title in ("2026 in politics: a tariff showdown", "Weekly Recap: IBM files",
                      "Tariff decisions: 2026 in review", "Year-End Tariff Review",
                      "Friday News Roundup: tariffs"):
            self.assertTrue(retrospective(title), title)
        for title in ("Year-end spending approved", "Tiger recaptured",
                      "Tariff decision - Wyoming Livestock Roundup", "New import rules in 2026"):
            self.assertFalse(retrospective(title), title)

    def test_surprise_word_cannot_restore_a_recap(self):
        now = utc_now()
        def classify(title):
            event = Event("test","news","one","https://example.org/news",title,"",
                          now,now,now,now,now,"hash",SourceAuthority.SECONDARY_NEWS,
                          (Exposure("trade_tariffs","XLI","trade"),))
            result, = ConservativeEventClassifier().classify(event,99,now,ResearchPolicy())
            return result
        title = "Emergency tariffs effective immediately"
        self.assertEqual(classify(title).label, DecisionLabel.SHORT_CANDIDATE)
        blocked = classify("Weekly recap: "+title)
        self.assertEqual(blocked.label, DecisionLabel.NO_ACTION)
        self.assertIn("retrospective", blocked.gate_reasons[0])
