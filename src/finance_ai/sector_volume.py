"""Does heavy trading across sector ETFs distinguish rallies below trend?"""
import json
from math import isfinite
from pathlib import Path
from statistics import fmean, median

from .config import Settings
from .providers.alpaca_data import AlpacaMarketData
from .strategy_experiment import NY, digest
from .timeutils import parse_timestamp

FUNDS = ('SPY', 'DBC', 'IEF')
SECTORS = 'XLB XLE XLF XLI XLK XLP XLU XLV XLY'.split()
HOLD = 5


def panel():
    path = Path('research_runs/sector-volume-20261217.json')
    if path.exists():
        raw = json.loads(path.read_bytes())
    else:
        cfg = Settings.from_env()
        market = AlpacaMarketData(cfg.alpaca_api_key, cfg.alpaca_secret_key, 'sip')
        raw = market.daily_bars_batch([*FUNDS, *SECTORS], '2016-01-04', '2026-12-17T21:00:00Z')
    days = []
    for s in (*FUNDS, *SECTORS):
        dates = [parse_timestamp(r['t']).astimezone(NY).date().isoformat() for r in raw[s]]
        if (dates != sorted(set(dates)) or len(dates) != 2756 or dates[0] != '2016-01-04'
                or dates[-1] != '2026-12-17' or (days and dates != days)):
            raise ValueError('Inconsistent sessions')
        if any(not isfinite(r[k]) or r[k] <= 0 for r in raw[s] for k in ('c','o','v')):
            raise ValueError('Invalid market data')
        days = dates
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        with path.open('x') as f:
            json.dump(raw, f, allow_nan=False)
    return days, raw


def classify(raw, i):
    if i < 49:
        raise ValueError('Need 50 completed sessions')
    spy = raw['SPY']
    up = [s for s in SECTORS if raw[s][i]['c'] > raw[s][i-1]['c']]
    strong = [s for s in up if raw[s][i]['v'] > median(r['v'] for r in raw[s][i-20:i])]
    rally = (spy[i-1]['c'] < spy[i]['c'] < fmean(r['c'] for r in spy[i-49:i+1])
             and len(up) >= 5)
    return dict(rally=rally, up=len(up), strong=strong)


def episodes(raw, *, repeat=False):
    rows = []
    for i in range(49, len(raw['SPY'])-HOLD):
        if rows and i < rows[-1]['index'] + HOLD:
            continue
        state = classify(raw, i)
        if state['rally'] and (not repeat or (i >= 50 and classify(raw, i-1)['rally'])):
            returns = {s: raw[s][i+HOLD]['c']*.999/(raw[s][i+1]['o']*1.001)-1 for s in FUNDS}
            rows.append(dict(index=i, confirmed=len(state['strong']) >= 5, **returns))
    return rows


def summary(rows):
    if not rows:
        return {}
    return dict(n=len(rows), positive=sum(r['SPY']>0 for r in rows),
                **{s:round(100*median(r[s] for r in rows), 3) for s in FUNDS},
                beats_dbc=sum(r['SPY']>r['DBC'] for r in rows),
                beats_ief=sum(r['SPY']>r['IEF'] for r in rows))


def main():
    days, raw = panel()
    print(digest(raw), days[-1], classify(raw, len(days)-1))
    repeated = episodes(raw, repeat=True)
    for flag in (True, False):
        print('repeat', flag, summary([r for r in repeated if r['confirmed']==flag]))
    rows = episodes(raw)
    for start, end in [('2016','2023'), ('2023','2027'), ('2016','2027')]:
        for confirmed in (True, False):
            print(start, end, confirmed, summary([r for r in rows if r['confirmed']==confirmed
                  and start<=days[r['index']] and days[r['index']+HOLD]<end]))


if __name__ == '__main__':
    main()
