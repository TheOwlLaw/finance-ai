from unittest import TestCase
from analysis.praise_yield import START,measure,timedelta


def row(title,minute,delay=1):
    end = START+timedelta(minutes=minute)
    times = [end-timedelta(minutes=delay),end,end,end]
    return (title,*(v.isoformat() for v in times))


class SearchYieldTests(TestCase):
    def test_repeated_publisher_and_reversed_speaker(self):
        rows = [row("Trump praises Apple CEO Tim Cook - News",5),
                row("TRUMP praises   Apple CEO Tim Cook - Other",6),
                row("Apple CEO backs Trump - Wire",8)]
        result = measure(reversed(rows),START+timedelta(hours=1))
        self.assertEqual((result["receipts"],result["repeats"],result["unique"]),(3,1,2))
        self.assertEqual((result["attributed"],result["timely"]),(1,1))

    def test_prior_headline_late_and_future(self):
        rows = [row("Trump backs Boeing - A",-2),row("Trump backs Boeing - B",5),
                row("Trump praises Apple CEO Tim Cook - C",31,16),row("Trump backs Intel",61)]
        result = measure(rows,START+timedelta(hours=1))
        self.assertEqual((result["receipts"],result["repeats"],result["stale"]),(2,1,1))
        self.assertEqual((result["executive"],result["timely"]),(1,0))
