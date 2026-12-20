from unittest import TestCase
from unittest.mock import Mock
from analysis.dal_history import reconcile, Decimal


class HistoryTests(TestCase):
    def row(self, balance, code="P"):
        data = {"transactionCoding/transactionCode":code,
                "transactionAmounts/transactionAcquiredDisposedCode/value":"A",
                "ownershipNature/directOrIndirectOwnership/value":"I",
                "securityTitle/value":"Common Stock",
                "transactionDate/value":"2026-12-16",
                "transactionAmounts/transactionShares/value":"10",
                "transactionAmounts/transactionPricePerShare/value":"80.1111",
                "postTransactionAmounts/sharesOwnedFollowingTransaction/value":str(balance)}
        row = Mock()
        row.findtext.side_effect = data.get
        return row

    def test_prior_shares_excluded_and_same_day_aggregated(self):
        self.assertEqual(reconcile(100,[self.row(110),self.row(120)]),
                         (120,Decimal("1602.2220"),{"2026-12-16":20}))

    def test_discontinuous_or_unexpected(self):
        for rows in [[],[self.row(111)],[self.row(110,"S")],[self.row(110),self.row(110)]]:
            with self.assertRaises(ValueError):
                reconcile(100,rows)
