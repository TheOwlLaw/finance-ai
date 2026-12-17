import unittest

from finance_ai.sector_volume import classify, episodes, FUNDS, SECTORS
from finance_ai.sector_volume_forward import score


class SectorVolumeTests(unittest.TestCase):
    def setUp(self):
        self.raw = {s: [dict(o=100, c=100, v=10) for i in range(61)]
                    for s in [*FUNDS, *SECTORS]}
        for s in ['SPY', *SECTORS]:
            for i in range(48,61):
                self.raw[s][i]['c'] = 80+i-48
        for s in SECTORS[:5]:
            self.raw[s][50]['v'] = 11

    def test_threshold(self):
        self.assertEqual(classify(self.raw,50)['strong'],SECTORS[:5])
        self.raw['SPY'][51]['c'] = 1000
        self.assertTrue(classify(self.raw,50)['rally'])
        self.assertFalse(classify(self.raw,51)['rally'])

    def test_spacing_and_repeat(self):
        self.assertEqual([r['index'] for r in episodes(self.raw)], [49,54])
        repeated = episodes(self.raw,repeat=True)
        self.assertEqual([r['index'] for r in repeated], [50,55])
        self.assertTrue(repeated[0]['confirmed'])
        self.assertAlmostEqual(repeated[0]['SPY'],87*.999/100.1-1)

    def test_forecast_pending(self):
        self.assertIsNone(score([51],self.raw,10)['positive'])
        result = score(list(range(51,56)),self.raw,10)
        self.assertFalse(result['positive'])
        self.assertAlmostEqual(result['returns']['SPY'],episodes(self.raw,repeat=True)[0]['SPY'])
