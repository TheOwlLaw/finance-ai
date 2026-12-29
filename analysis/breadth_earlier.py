"""Earlier independent dates for the fixed afternoon indicator. No orders."""
from time import sleep
from finance_ai.afternoon_history import measure, verify, ROOT, load
from analysis.delayed_news import clients,publish

BASE = ROOT.with_name("breadth-earlier-v1")


def earlier(market=None):
    days = load(BASE/"calendar.json")["days"]
    if len(days)!=63 or days!=sorted(set(days)) or days[-1]!="2026-09-16":
        raise ValueError("Unexpected sample")
    for d in days:
        path = BASE/(d+".json")
        if market is not None and not path.exists():
            publish(path,measure(d,market))
            print(d,flush=True)
            sleep(1)
        row = load(path)
        verify(row,d)
        yield row


if __name__=="__main__":
    broker,market = clients()
    path = BASE/"calendar.json"
    if not path.exists():
        days = [d["date"] for d in broker.calendar("2026-05-01","2026-09-16")
                if d["open"]=="09:30" and d["close"]=="16:00"]
        publish(path,dict(days=days[-63:]))
    print(len(list(earlier(market))))
