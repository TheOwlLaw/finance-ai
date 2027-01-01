from unittest import TestCase

from analysis.chip_news_history import events


class NewsHistory(TestCase):
    def test_revision_time_and_overlapping_windows(self):
        days = [f"2026-12-{n:02}" for n in (1, 2, 3, 4, 7, 8, 9, 10)]
        prices = {s: {d: {"o": 100, "c": 100} for d in days}
                  for s in ("NVDA", "SOXX", "SPY")}
        prices["NVDA"][days[2]]["o"] = 110
        def item(day):
            return dict(id=day, headline="Nvidia export restrictions", source="Sample",
                        created_at="2026-12-01T12:00:00Z",
                        updated_at=f"2026-12-{day:02}T15:00:00Z")
        rows = list(events([item(n) for n in (22, 9, 3, 2)], days, prices))
        self.assertEqual([r[2] for r in rows], ["measured", "overlap", "pending"])
        self.assertTrue(rows[0][3]["trails_both"])
