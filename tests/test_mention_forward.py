import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from analysis import mention_forward as m


class Forward(unittest.TestCase):
    def test_filter(self):
        start = m.START
        def row(i,title,delay):
            return (i,title,start.isoformat(),(start+delay*m.MIN).isoformat())
        data = [row(1,"IBM and HPE",1),row(2,"HPE",2),row(3,"HPE",3),row(4,"IBM",16)]
        cal = [dict(date="2026-12-30",open="09:30",close="16:00")]
        results = list(m.candidates(data,start+20*m.MIN,cal))
        self.assertEqual([r[-1]["event"] for r in results],[2])

    def test_registration_and_missed(self):
        with TemporaryDirectory() as tmp, patch.object(m,"utc_now") as clock, patch.object(m,"digest",return_value=m.PIN):
            root = m.Path(tmp)
            db = root/"test.db"
            m.publish(root/m.BASE/"calendar.json",[{},dict(date="2026-12-30",open="09:30",close="16:00")])
            with m.closing(m.sqlite3.connect(db)) as c:
                c.executescript("""CREATE TABLE events(id,provider);
                CREATE TABLE event_versions(id,event_id,title,published_at,retrieved_at,version,authority);
                INSERT INTO events VALUES (1,'Breaking World News');""")
                for i,name in enumerate(["HPE","IBM"]):
                    dt = (m.START+(i+1)*m.MIN).isoformat()
                    c.execute("INSERT INTO event_versions VALUES (?,1,?,?,?,1,'secondary_news')",(i,name,dt,dt))
                c.commit()
            clock.return_value = m.START+m.MIN
            self.assertEqual(m.report(root,db,True)[0]["Status"],"Registered")
            clock.return_value = m.parse_timestamp("2026-12-30T14:35Z")
            self.assertEqual([r["Status"] for r in m.report(root,db,True)],["Registered","Missed"])
