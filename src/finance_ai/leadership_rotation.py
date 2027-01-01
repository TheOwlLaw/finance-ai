"""Read-only leadership rotation. Use next-open execution and carried holdings."""
import json
from pathlib import Path
from statistics import median

from .config import Settings
from .insider_experiment import daily_prices
from .providers.alpaca_data import AlpacaMarketData
from .strategy_experiment import digest

FUNDS = ('SPY','RSP','QQQ')


def panel():
    path = Path('research_runs/leadership-20261216.json')
    if not path.exists():
        settings = Settings.from_env()
        market = AlpacaMarketData(settings.alpaca_api_key,settings.alpaca_secret_key,'sip')
        raw = market.daily_bars_batch(FUNDS,'2016-01-04','2026-12-16T21:00:00Z')
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(raw))
    raw = json.loads(path.read_bytes())
    prices = {s:daily_prices(raw[s]) for s in FUNDS}
    days = sorted(prices['SPY'])
    if days[0]!='2016-01-04' or days[-1]!='2026-12-16' or any(sorted(p)!=days for p in prices.values()):
        raise ValueError('misaligned leadership data')
    return days,prices,digest(raw)


def signal(prices,days,i):
    if i<63:
        raise ValueError('need 64 closes')
    def relative(d):
        return prices['RSP'][d]['c']/prices['SPY'][d]['c']
    ratio = relative(days[i])/relative(days[i-63])-1
    return ('RSP' if ratio>0 else 'QQQ'),ratio


def replay(prices,days,start,end,offset,bps, *, selector=signal):
    entries = [i for i in range(64,len(days)) if start<=days[i]<end][offset::21]
    last = max(d for d in days if d<end)
    rate = bps/10000
    wealth,peak,drawdown = 1.,1.,0.
    held = None
    switches = 0
    targets = {days[i]:selector(prices,days,i-1)[0] for i in entries}
    for day in days[entries[0]:]:
        if day>last:
            break
        target = targets.get(day,held)
        if target!=held:
            if held:
                wealth *= prices[held][day]['o']*(1-rate)
                switches += 1
            wealth /= prices[target][day]['o']*(1+rate)
            held = target
        value = wealth*prices[held][day]['c']*((1-rate) if day==last else 1)
        peak = max(peak,value)
        drawdown = min(drawdown,value/peak-1)
    passive = {s:prices[s][last]['c']*(1-rate)/(prices[s][days[entries[0]]]['o']*(1+rate))-1
               for s in FUNDS}
    return dict(strategy=value-1,drawdown=drawdown,switches=switches,
                mix=(passive['QQQ']+passive['RSP'])/2,**passive)


def main():
    days,prices,sha = panel()
    print(sha,days[-1],signal(prices,days,len(days)-1))
    for start,end in [('2017','2023'),('2023','2027'),('2017','2027')]:
        for cost in (10,30):
            rows = [replay(prices,days,start,end,i,cost) for i in range(21)]
            print(start,end,cost,{k:round(median(r[k] for r in rows),4) for k in rows[0]},
                  {k:sum(r['strategy']>r[k] for r in rows) for k in (*FUNDS,'mix')})


if __name__=='__main__':
    main()
