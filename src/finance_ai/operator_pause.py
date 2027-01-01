"""Local paper controls shared with running workers via the execution ledger."""
from .timeutils import isoformat, utc_now

PAUSE = "Paused from control center"


def token(db):
    with db.connect() as c:
        if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='operator_pause'").fetchone():
            row = c.execute("SELECT stamp FROM operator_pause WHERE id=1").fetchone()
            return row[0] if row else None


def change(db, resume_token=None):
    """A manual pause survives temporary broker holds and automatic recovery."""
    with db.connect() as c:
        c.execute("BEGIN IMMEDIATE")
        now = isoformat(utc_now())
        c.execute("CREATE TABLE IF NOT EXISTS operator_pause(id INTEGER PRIMARY KEY, stamp TEXT NOT NULL)")
        if resume_token is not None:
            if not c.execute("DELETE FROM operator_pause WHERE id=1 AND stamp=?", (resume_token,)).rowcount:
                return False
            c.execute("""UPDATE execution_control SET frozen=0, reason='Operator resumed', updated_at=?
                         WHERE id=1 AND frozen=1 AND reason=?""", (now, PAUSE))
            return True
        if not c.execute("INSERT OR IGNORE INTO operator_pause VALUES(1,?)", (now,)).rowcount:
            return False
        c.execute("""CREATE TRIGGER IF NOT EXISTS preserve_operator_pause
            AFTER UPDATE ON execution_control WHEN NEW.id=1 AND NEW.frozen=0
            AND EXISTS(SELECT 1 FROM operator_pause WHERE id=1)
            BEGIN
                UPDATE execution_control SET frozen=1, reason='Paused from control center' WHERE id=1;
            END""")
        c.execute("""INSERT INTO execution_control VALUES(1,1,?,?)
                     ON CONFLICT(id) DO UPDATE SET frozen=1, reason=excluded.reason,
                     updated_at=excluded.updated_at WHERE execution_control.frozen=0""", (PAUSE, now))
        return True
