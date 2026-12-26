from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase

from finance_ai.chip_evidence import references


class Evidence(TestCase):
    def test_exact_identity_and_first_receipt(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"db"
            url = "https://www.whitehouse.gov/news/a"
            with closing(sqlite3.connect(path)) as db, db:
                db.executescript("CREATE TABLE events(id,canonical_url,provider); CREATE TABLE event_versions(event_id,title,summary,published_at,retrieved_at);")
                for i, (link, title) in enumerate([(url, "S. 6088"), (url+"/b", "S. 60880"),
                        ("https://www.whitehouse.gov.example.org/", "S. 6088"),
                        (url+"/c", "H.R. 6088")]):
                    db.execute("INSERT INTO events VALUES(?,?,?)",(i,link,"White House"))
                    for day in (26,24,20):
                        db.execute("INSERT INTO event_versions VALUES(?,?,?,?,?)",
                            (i,title,"","2026-12-23T00:00:00Z",f"2026-12-{day}T00:00:00Z"))
            self.assertEqual(references(path),[("2026-12-24T00:00:00+00:00",url)])
