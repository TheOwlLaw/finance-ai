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

    def test_incidental_urgency_cannot_create_trade_direction(self):
        now = utc_now()
        for phrase in ("no surprise", "not unexpected", "emergency fund",
                       "immediately after Christmas", "nonemergency", "surprised",
                       "urges Congress to immediately", "emergency services"):
            event = Event("test", "news", "one", "https://example.org/news",
                          "Tariff decision approved", phrase, now, now, now, now, now,
                          "hash", SourceAuthority.SECONDARY_NEWS,
                          (Exposure("trade_tariffs", "XLI", "trade"),))
            result, = ConservativeEventClassifier().classify(event, 99, now, ResearchPolicy())
            self.assertEqual(result.label, DecisionLabel.NO_ACTION, phrase)
            self.assertTrue(any("novelty" in r for r in result.gate_reasons))

    def test_independent_surprise_survives_incidental_timing(self):
        from finance_ai.research import surprise_evidence
        self.assertTrue(surprise_evidence("Unexpected tariff decision immediately after meeting"))
        self.assertTrue(surprise_evidence("Emergency rate cut effective immediately"))

    def test_urgency_alone_cannot_confirm_a_secondary_report(self):
        now = utc_now()
        event = Event("test", "news", "one", "https://example.org/news",
                      "Unexpected emergency tariff debate", "Unapproved measures",
                      now, now, now, now, now, "hash", SourceAuthority.SECONDARY_NEWS,
                      (Exposure("trade_tariffs", "XLI", "trade"),))
        result, = ConservativeEventClassifier().classify(event, 99, now, ResearchPolicy())
        self.assertEqual(result.label, DecisionLabel.NO_ACTION)
        self.assertTrue(any("confirmed action" in r for r in result.gate_reasons))

    def test_conditions_and_denials_are_not_confirmed_actions(self):
        now = utc_now()
        for title in ("Unexpected halt to talks unless sanctions lifted",
                      "Emergency tariffs effective only if talks fail",
                      "Unexpected tariff decision not yet approved",
                      "No final decision on emergency tariffs",
                      "Emergency tariffs effective immediately if approved"):
            event = Event("test", "news", "one", "https://example.org/news",
                          title, "", now, now, now, now, now, "hash",
                          SourceAuthority.SECONDARY_NEWS,
                          (Exposure("trade_tariffs", "XLI", "trade"),))
            result, = ConservativeEventClassifier().classify(event, 99, now, ResearchPolicy())
            self.assertEqual(result.label, DecisionLabel.NO_ACTION, title)
            self.assertTrue(any("confirmed action" in r for r in result.gate_reasons), title)
