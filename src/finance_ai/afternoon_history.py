"""Replay the fixed afternoon rule on full sessions before first registration."""
from collections import Counter
from datetime import timedelta
import json
from pathlib import Path
from statistics import fmean
from time import sleep

from .afternoon_breadth import (SECTORS, FUNDS, LIMITS, at, predict, load, store,
                                 Settings, AlpacaMarketData, AlpacaPaperBroker, parse_timestamp)
from .inventory_quotes import boundary, MissingQuote

ROOT = Path('research_runs/afternoon-history-v1')


def measure(day, market):
    if day >= '2026-12-17' or market.feed != 'sip':
        raise ValueError('Historical SIP sessions only')
    symbols = SECTORS+['SPY']
    start, noon = at(day,'09:35'),at(day,'12:00')
    bars = market.adjusted_minutes_batch(symbols,start.isoformat(),(noon+timedelta(seconds=59)).isoformat())
    def prices(when):
        values = {}
        for s in symbols:
            matches = [r['o'] for r in bars[s] if parse_timestamp(r['t'])==when]
            if len(matches)!=1:
                return None
            values[s] = matches[0]
        return values
    first,last = prices(start),prices(noon)
    if not first or not last:
        return dict(day=day,status='missing minute')
    call = predict(first,last)
    row = dict(day=day,first=first,last=last,**call)
    try:
        entry = boundary(market,at(day,'13:00'),LIMITS,FUNDS)
        exit_quotes = boundary(market,at(day,'15:50'),LIMITS,FUNDS)
    except MissingQuote as error:
        return dict(row,status='unavailable',reason=str(error))
    returns = {s:exit_quotes[s]['bid']/entry[s]['ask']-1 for s in FUNDS}
    return dict(row,status='measured',entry=entry,exit=exit_quotes,returns=returns)


def summarize(rows):
    valid = [r for r in rows if r['status']=='measured']
    result = {}
    for s in FUNDS:
        gaps = [10000*(r['returns'][r['target']]-r['returns'][s]) for r in valid]
        result[s] = dict(wins=sum(g>0 for g in gaps),ties=gaps.count(0),
                         losses=sum(g<0 for g in gaps),mean_bps=round(fmean(gaps),3) if gaps else None)
    return result


def main():
    ROOT.mkdir(parents=True,exist_ok=True)
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    market = AlpacaMarketData(*auth,feed='sip')
    calendar = AlpacaPaperBroker(*auth).calendar('2026-11-01','2026-12-16')
    days = [r['date'] for r in calendar if r['close'][:5]=='16:00' and r['open'][:5]=='09:30'][-20:]
    if len(days)!=20 or days!=sorted(set(days)) or days[-1]!='2026-12-16':
        raise ValueError('Unexpected session calendar')
    rows = []
    for day in days:
        path = ROOT/(day+'.json')
        if not path.exists():
            store(path,measure(day,market))
            sleep(1)
        row = load(path)
        if row['day']!=day:
            raise ValueError('Unexpected archive date')
        rows.append(row)
        print(day,row['status'],row.get('target'),row.get('reason',''),flush=True)
    print(Counter(r['status'] for r in rows),summarize(rows))


if __name__=='__main__':
    main()
