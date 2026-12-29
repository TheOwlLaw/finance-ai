"""Fixed-start first-session entry timing replay. Both comparison legs use bid/ask quotes."""
from pathlib import Path
from analysis import delayed_news as n
from analysis.purchase_quotes import normalize, point_reason

BASE = Path("research_runs/dbc-entry-delay")
START = n.parse_timestamp("2026-12-29T14:35Z")
END = n.parse_timestamp("2026-12-29T19:00Z")
DELAYS = (0,10,25,55,85)
NAMES = ("DBC","SPY")


def observation(root,at,market=None):
    path = root/BASE/at.strftime("%Y%m%d-%H%M.json")
    due = at+16*n.MIN
    if n.utc_now()<due:
        raise ValueError("Not available")
    if not path.exists() and market is not None:
        raw = n.latest(market,at,["DBC"])
        n.publish(path,dict(at=at.isoformat(),raw=raw,checked=n.utc_now().isoformat()))
    saved = n.load(path)
    if saved["at"]!=at.isoformat() or not due<=n.parse_timestamp(saved["checked"])<=n.utc_now():
        raise ValueError("Invalid capture")
    quotes = {s:normalize(saved["raw"].get(s)) for s in NAMES}
    return quotes,{s:point_reason(quotes,s,at) for s in NAMES}


def report(root,market=None):
    samples = {d:observation(root,START+d*n.MIN,market) for d in DELAYS}
    end,status = observation(root,END,market)
    return calculate(samples,end,status)


def calculate(samples,end,status):
    def growth(first,s):
        return end[s]["bid"]/first[s]["ask"]*.999/1.001
    initial,check = samples[0]
    if check["SPY"]!="pass" or any(status[s]!="pass" for s in NAMES):
        raise ValueError("Missing reference or exit")
    reference = growth(initial,"SPY")
    rows = []
    for delay in DELAYS:
        first,checks = samples[delay]
        row = {"Delay (min)":delay}
        if any(checks[s]!="pass" for s in NAMES):
            rows.append(dict(row,Status="Unpaired"))
            continue
        dbc,spy = (growth(first,s) for s in NAMES)
        rows.append({**row,"Status":"Measured","DBC (%)":100*(dbc-1),
                     "Same entry vs SPY (pp)":100*(dbc-spy),
                     "Waiting effect (pp)":100*(spy-reference),
                     "Vs original SPY (pp)":100*(dbc-reference)})
    return rows


if __name__=="__main__":
    for row in report(Path.cwd(),n.clients()[1]):
        print(row)
