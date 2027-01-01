"""Compare a fixed 126-session signal across price feeds on identical dates."""
from pathlib import Path
from statistics import median
from analysis.dbc_ridge import panel, clients, load
from analysis.forecast_watch import publish
from analysis.leader_lag import read, choose_target
from finance_ai.insider_experiment import daily_prices
from finance_ai.config import Settings
from finance_ai.providers.alpaca_data import AlpacaMarketData

CACHE = Path("research_runs/leader-feed-dec28.json")


def ranks(days,prices,strategy):
    if strategy["lookback"]!=126 or len(days)!=127 or days!=sorted(set(days)):
        raise ValueError("Unexpected lookback")
    if any(d not in prices[s] for d in days for s in strategy["symbols"]):
        return None
    history = {s:[prices[s][d]["c"] for d in days] for s in strategy["symbols"]}
    winner = choose_target(history,strategy)
    scores = sorted([(100*(p[-1]/p[0]-1),s) for s,p in history.items()],reverse=True)
    return winner,scores[0][0]-scores[1][0],scores


def run():
    strategy = read("config/paper_trial_v1.json")["strategy"]
    names = strategy["symbols"]
    days,old = panel(names)
    days = [d for d in days if d>="2025-01-01"]
    if not CACHE.exists():
        cfg = Settings.from_env()
        _,sip = clients()
        iex = AlpacaMarketData(cfg.alpaca_api_key,cfg.alpaca_secret_key,"iex")
        if sip.feed!="sip" or iex.feed!="iex":
            raise ValueError("Feed mismatch")
        raw = {m.feed:m.daily_bars_batch(names,days[0],days[-1]+"T23:59:59Z") for m in (sip,iex)}
        for data in raw.values():
            for s in names:
                daily_prices(data[s])
        publish(CACHE,raw)
    raw = load(CACHE)
    for feed in ("sip","iex"):
        prices = {s:daily_prices(raw[feed][s]) for s in names}
        pairs = [(ranks(days[i-126:i+1],old,strategy),ranks(days[i-126:i+1],prices,strategy))
                 for i in range(126,len(days)) if days[i]>="2026-01-01"]
        valid = [(a,b) for a,b in pairs if b]
        tight = [(a,b) for a,b in valid if a[1]<1]
        print("under 1 pp",len(tight),"winner changes",sum(a[0]!=b[0] for a,b in tight))
        if valid:
            print("closest",min(a[1] for a,b in valid),"max lead shift",
                  max(abs(a[1]-b[1]) for a,b in valid))
        changes = [a[1] for a,b in valid if a[0]!=b[0]]
        print(feed,len(pairs),len(valid),len(changes),median(changes) if changes else None,
              "DBC",sum(a[0]=="DBC" for a,b in valid),sum(a[0]=="DBC" and b[0]!="DBC" for a,b in valid))
        print("latest",pairs[-1][1])


if __name__=="__main__":
    run()
