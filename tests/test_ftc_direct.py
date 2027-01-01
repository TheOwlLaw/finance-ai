from unittest import TestCase
from analysis.ftc_direct import track,parse,parse_timestamp,STOP


class FTCStudy(TestCase):
    def test_baseline_and_repeat(self):
        def receipt(t,*urls):
            return dict(checked=t,items=[dict(title="FTC Sues Google",date="2026-12-29",url=u) for u in urls])
        first = receipt("2026-12-29T14:10Z","a")
        second = receipt("2026-12-29T15:00Z","a","b","c")
        _,count,news,events = track([first,second],STOP)
        self.assertEqual(count,3)
        self.assertEqual([r["Status"] for r in news],["Baseline","Tracked","Review only"])
        self.assertEqual(parse_timestamp(events[0]["start"]),parse_timestamp("2026-12-29T15:15Z"))
        self.assertEqual(len(events),1)
        with self.assertRaises(ValueError):
            track([second,first],STOP)

    def test_date_and_ambiguity(self):
        first = dict(checked="2026-12-29T14:10Z",items=[])
        items = [dict(title=t,date="2026-12-29",url=t) for t in
                 ["FTC Sues Google","FTC Sues Google and Microsoft","Google conference"]]
        later = dict(checked="2026-12-30T13:10Z",items=items)
        _,_,news,events = track([first,later],STOP)
        self.assertEqual(len(news),1)
        self.assertFalse(events)

    def test_source(self):
        xml = b"<rss><channel><item><title>FTC Sues Roblox</title><link>https://www.ftc.gov/news-events/news/press-releases/a</link><pubDate>Tue, 22 Dec 2026 07:00:00 -0500</pubDate></item></channel></rss>"
        self.assertEqual(parse(xml)[0]["date"],"2026-12-22")
        with self.assertRaises(ValueError):
            parse(xml.replace(b"www.ftc.gov",b"example.org"))
