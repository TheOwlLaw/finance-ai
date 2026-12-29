from unittest import TestCase
from unittest.mock import patch
from analysis.disclosed_before import groups, q, NY


class BeforeTests(TestCase):
    @patch.object(q,"NAMES",["ABC","DEF"])
    @patch.object(q,"match",side_effect=lambda title:dict(symbol=title))
    def test_holiday_and_rounding(self, match):
        calendar = [dict(date="2026-12-24",open="09:30",close="13:00"),
                    dict(date="2026-12-28",open="09:30",close="16:00")]
        hits = [dict(title="ABC",published="2026-12-24T16:06:53Z"),
                dict(title="DEF",published="2026-12-25T08:00:00Z")]
        result = groups(dict(hits=hits),calendar)
        self.assertEqual([t.astimezone(NY).strftime("%d %H:%M") for t in result],["24 11:22","28 09:35"])
        with self.assertRaises(ValueError):
            groups(dict(hits=hits[:1]),calendar)
