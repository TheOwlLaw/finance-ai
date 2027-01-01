import unittest

from finance_ai.insider_clusters import clusters


def filing(day, owner, ticker='ABC', issuer='1'):
    return dict(issuer_cik=issuer, symbol=ticker, owner_cik=owner,
                accession=f'{day}-{owner}-{ticker}-{issuer}',
                purchase_notional_usd='100000', filing_date='2025-' + day)


class ClusterTest(unittest.TestCase):
    def test_distinct_owner_and_issuer(self):
        rows = [filing('03-30', '02'), filing('04-01', '2'),
                filing('04-02', '3', issuer='4'), filing('04-03', '3', ticker='XYZ'),
                filing('04-04', '')]
        self.assertEqual(list(clusters(rows + rows)), [])

    def test_second_public_date_and_cooldown(self):
        rows = [filing('03-30', '1'), filing('04-06', '2'), filing('04-07', '3'),
                filing('05-05', '1'), filing('05-06', '2')]
        result = list(clusters(reversed(rows)))
        self.assertEqual([r['filing_date'] for r in result], ['2025-04-06', '2025-05-06'])
        self.assertEqual(result[0]['supporting_accessions'], [r['accession'] for r in rows[:2]])
        self.assertEqual(list(clusters(rows[:2])), result[:1])

    def test_eight_days_excluded(self):
        self.assertFalse(list(clusters([filing('01-01', '1'), filing('01-09', '2')])))

    def test_conflict(self):
        row = filing('03-01', '1')
        with self.assertRaises(ValueError):
            list(clusters([row, dict(row, owner_cik='3')]))

    def test_sensitivity(self):
        from finance_ai.insider_clusters import sensitivity
        rows = [dict(status='evaluated', issuer_cik=i, excess_return=v)
                for i, v in [('1', .1), ('1', .9), ('2', -.1)]]
        rows.append(dict(status='missing_security_prices', benchmark_return=.1))
        stats = sensitivity(rows)
        self.assertAlmostEqual(stats['without_top_percent'], 0)
        self.assertAlmostEqual(stats['issuer_weighted'], .2)
        self.assertAlmostEqual(stats['missing_as_loss'], -.05)

    def test_identity_check(self):
        from finance_ai.insider_clusters import identity_check
        rows = [dict(status='evaluated', symbol=s, excess_return=v)
                for s, v in [('ABC', .9), ('XYZ', -.1)]]
        stats = identity_check(rows, {'ABC': {'1', '2'}, 'XYZ': {'3'}})
        self.assertEqual(stats, dict(single_issuer_count=1, single_issuer_mean=-.1))

    def test_placeholder(self):
        rows = [filing('01-01', owner, ticker='NONE') for owner in ('1', '2')]
        self.assertEqual(list(clusters(rows)), [])
