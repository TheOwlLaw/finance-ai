from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from finance_ai.providers.official import calendar_events, january_bls
from finance_ai.storage import Database
from finance_ai.timeutils import parse_timestamp


class AgencyCalendarTests(TestCase):
    def test_utc_unfold_and_no_invented_clock(self):
        payload = (b'BEGIN:VEVENT\r\r\nSUMMARY:Personal Income and Outlays\\, Decem\r\n ber 2026\r\n'
                   b'DTSTART;VALUE=DATE-TIME:20270128T133000Z\r\nUID:abc\r\nEND:VEVENT\r\n'
                   b'BEGIN:VEVENT\nSUMMARY:No time\nDTSTART:20270101\nEND:VEVENT\n'
                   b'BEGIN:VEVENT\nSUMMARY:Cancelled\nDTSTART:20270101T123000Z\nSTATUS:CANCELLED\nEND:VEVENT')
        event, = calendar_events('BEA',payload,'https://www.bea.gov/')
        self.assertEqual(event.title,'Personal Income and Outlays, December 2026')
        self.assertEqual(event.category,'pce')
        self.assertEqual(event.expected_release_at,parse_timestamp('2027-01-28T13:30:00Z'))
        with TemporaryDirectory() as tmp:
            db = Database(Path(tmp)/'test.db')
            db.initialize()
            now = parse_timestamp('2026-12-15T22:00:00Z')
            db.store_scheduled_releases([event],now)
            updated, = calendar_events('BEA',payload.replace(b'0128T',b'0129T'),'https://www.bea.gov/')
            db.store_scheduled_releases([updated],now)
            with db.connect() as c:
                self.assertEqual(c.execute("select count(*) from scheduled_releases where status='upcoming'").fetchone()[0],1)

    def test_january_replaced_by_national_feed(self):
        text = 'January 2027' + ''.join(
            f'<td id="d01{day}"><p><strong>{title}<br></strong>December 2026<br>08:30 AM</p></td>'
            for day,title in [('08','Employment Situation'),('13','Consumer Price Index'),('14','Producer Price Index')])
        rows = january_bls(text.encode(),2027,'https://www.bls.gov/')
        self.assertEqual(rows[0].expected_release_at,parse_timestamp('2027-01-08T13:30:00Z'))
        with self.assertRaises(ValueError):
            january_bls(text.encode(),2028,'https://www.bls.gov/')
        with TemporaryDirectory() as tmp:
            db = Database(Path(tmp)/'test.db')
            db.initialize()
            now = parse_timestamp('2026-12-15T22:00:00Z')
            db.store_scheduled_releases(rows,now)
            db.store_scheduled_releases(rows,now)
            national = [replace(r,external_id=r.category) for r in rows]
            db.store_scheduled_releases(national,now)
            with db.connect() as c:
                counts = dict(c.execute('select status,count(*) from scheduled_releases group by status'))
            self.assertEqual(counts,dict(upcoming=3,superseded=3))
