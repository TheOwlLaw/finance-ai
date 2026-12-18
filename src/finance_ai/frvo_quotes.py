"""Historical IEX gate coverage and separate delayed SIP price comparison."""
from collections import Counter
from datetime import datetime, timedelta
import json
from pathlib import Path

from .config import Settings
from .inventory_quotes import boundary, MissingQuote
from .opening_quotes import quotes, sample, require_elapsed
from .providers.alpaca_data import AlpacaMarketData
from .strategy_experiment import NY, digest
from .timeutils import utc_now

SYMBOLS = ('FRVO', 'SPY')


def gap(first, last):
    if not first or not last:
        return None
    stock, benchmark = SYMBOLS
    return 100*(last[stock]['bid']/first[stock]['ask'] -
                last[benchmark]['bid']/first[benchmark]['ask'])


def coverage(legs):
    left, right = (legs[s]['status'] for s in SYMBOLS)
    if len(left) != len(right) or not left:
        raise ValueError('Inconsistent sample grid')
    valid = [a == b == 'ok' for a, b in zip(left, right)]
    return dict(stock=Counter(left), benchmark=Counter(right), paired=sum(valid),
                first=valid[0], after_five=sum(a and b for a,b in zip(valid,valid[5:])))


def main():
    opening = datetime(2026,12,17,9,30,tzinfo=NY)
    entry = opening + timedelta(minutes=5)
    exit_at = opening + timedelta(hours=1)
    require_elapsed(exit_at, utc_now())
    plan = json.loads(Path('config/paper_trial_v1.json').read_bytes())
    settings = Settings.from_env()
    auth = settings.alpaca_api_key, settings.alpaca_secret_key
    iex = AlpacaMarketData(*auth, feed='iex')
    sip = AlpacaMarketData(*auth, feed='sip')
    limits = dict(max_age_seconds=plan['max_quote_age_seconds'],
                  max_spread_bps=plan['max_spread_bps'], max_skew_seconds=5)
    report = dict(plan=digest(plan), limits=limits, windows={}, sip={}, excluded={}, spreads={})
    for key, start, count in [('entry',entry,600), ('exit',exit_at,1)]:
        times = [start + timedelta(seconds=i) for i in range(count)]
        since = start - timedelta(seconds=limits['max_age_seconds'])
        legs = {s:sample(quotes(iex,s,since,times[-1]),times,s,plan) for s in SYMBOLS}
        report['windows'][key] = dict(start=start.isoformat(), legs=legs, stats=coverage(legs))
        print(key, coverage(legs), flush=True)
        try:
            report['sip'][key] = boundary(sip,start,limits,SYMBOLS)
        except MissingQuote as exc:
            report['excluded'][key] = str(exc)
        # Measure displayed widths separately. Never substitute these quotes for a failed gate.
        try:
            displayed = boundary(sip,start,dict(limits,max_spread_bps=20000),SYMBOLS)
        except MissingQuote:
            continue
        report['spreads'][key] = {s:dict(quote=q,bps=10000*(q['ask']-q['bid'])/q['mid'])
                                  for s,q in displayed.items()}
        print(key, {s:round(v['bps'],2) for s,v in report['spreads'][key].items()})
    report['sip_gap_pp'] = gap(report['sip'].get('entry'),report['sip'].get('exit'))
    path = Path('research_runs') / ('frvo-quotes-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,allow_nan=False)
    print(report['excluded'],report['sip_gap_pp'],path)


if __name__ == '__main__':
    main()
