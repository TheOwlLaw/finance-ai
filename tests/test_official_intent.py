from unittest import TestCase
from analysis.official_intent import audit, proposal


def item(title):
    return dict(title=title,url="https://example.org")


class IntentTests(TestCase):
    def test_distinct_actors_and_copies(self):
        title = "Trump wants the government to buy NVIDIA stock"
        self.assertEqual(proposal(title)["symbol"],"NVDA")
        rows = [item(title+" - Publisher"),item(title.upper()+" - Wire"),
                item("Trump recommends buying NVIDIA shares"),
                item("Trump buys NVIDIA shares"),item(title+"?")]
        self.assertEqual(audit(rows),(5,4,dict(direct=1,proposal=1,other=1,question=1)))

    def test_conflicting_suffix_cannot_change_with_order(self):
        title = "Trump recommends buying Apple shares"
        rows = [item(title),item(title+" - Denied")]
        self.assertEqual(audit(rows),audit(rows[::-1]))
        self.assertEqual(audit(rows)[2],{"ambiguous":1})

    def test_doubt_and_issuer_boundary(self):
        for text in ("Trump wants the government to buy Intel stock options",
                     "Trump wants the government to buy Apple shares - Satire",
                     "Trump wants the government to buy Microsoft stock?"):
            self.assertIsNone(proposal(text))
