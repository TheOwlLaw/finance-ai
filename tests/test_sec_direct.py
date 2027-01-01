from unittest import TestCase
from datetime import timedelta
from analysis.sec_direct import target,track,START,STOP,parse,parse_timestamp


class DirectTests(TestCase):
    def test_company_as_target(self):
        self.assertEqual(target("SEC Charges Microsoft Corporation With Fraud"),"MSFT")
        self.assertEqual(target("SEC Settles Charges Against Apple Inc. for Reporting Failures"),"AAPL")
        for title in ("SEC Charges Former Microsoft Executive With Fraud","SEC Charges Apple Supplier With Fraud",
                      "SEC Charges Amazon and Google With Fraud","SEC Sues Tesla?","SEC Charges NVIDIA CEO"):
            self.assertIsNone(target(title))

    def test_timing(self):
        def record(minutes,*urls):
            return dict(checked=(START+timedelta(minutes=minutes)).isoformat(),items=[
                dict(url=u,title="SEC Charges Tesla With Fraud",published=START.isoformat()) for u in urls])
        rows = [record(0,"a"),record(30,"a","b","c"),record(31,"d")]
        _,_,count,news,events = track(rows,STOP)
        self.assertEqual(count,4)
        self.assertEqual([r["Status"] for r in news],["Baseline","Tracked","Review only","Review only"])
        self.assertEqual(len(events),1)
        self.assertEqual(parse_timestamp(events[0]["start"]),START+timedelta(minutes=45))
        self.assertFalse(track([record(0),record(31,"d")],STOP)[-1])

    def test_source(self):
        xml = b"<rss><channel><item><title>SEC Charges Tesla</title><link>https://www.sec.gov/newsroom/press-releases/a</link><pubDate>Tue, 22 Dec 2026 07:00:00 -0500</pubDate></item></channel></rss>"
        self.assertEqual(len(parse(xml)),1)
        with self.assertRaises(ValueError):
            parse(xml.replace(b"www.sec.gov",b"example.org"))
