from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from analysis.tagged_minute import START, END, WINDOW, capture, compare


class MinuteNews(TestCase):
    def test_pairing_and_closed_windows(self):
        def story(m,version="a"):
            return version,START,START+timedelta(minutes=m)
        a = dict(both=story(1),extra=story(15),late=story(16),changed=story(1))
        b = dict(both=story(3),slow=story(2),late=story(20),changed=story(1,"b"))
        self.assertEqual(compare(a,b,START+2*WINDOW),dict(both=1,minute_only=1,
            trader_only=1,neither=1,pending=0,conflict=1,median_lead_seconds=120))
        self.assertEqual(compare({"x":story(1)},{},START+WINDOW/2)["pending"],1)
        self.assertEqual(compare({},{"x":story(15)},START+WINDOW)["trader_only"],1)

    def test_study_end_freezes_first_versions(self):
        a = {"x":("v1",END-WINDOW,END)}
        b = {"x":("v2",END-WINDOW,END+WINDOW)}
        result = compare(a,b,END+WINDOW)
        self.assertEqual(result["minute_only"],1)
        self.assertEqual(result["conflict"],0)
        self.assertEqual(compare({},b,END+WINDOW)["neither"],0)

    def test_no_duplicate_slot_or_backfill(self):
        with TemporaryDirectory() as temp, patch("analysis.tagged_minute.watchlist",return_value={"A"}), patch(
                "analysis.tagged_minute.PIN","pin"), patch("analysis.tagged_minute.digest",return_value="pin"), patch(
                "analysis.tagged_minute.utc_now") as clock:
            market = Mock()
            market._get.return_value = {"news":[]}
            clock.return_value = START
            self.assertEqual(capture(Path(temp),market),"ok")
            self.assertEqual(capture(Path(temp),market),"recorded")
            clock.return_value = END
            self.assertEqual(capture(Path(temp),market),"outside")
            market._get.assert_called_once()
