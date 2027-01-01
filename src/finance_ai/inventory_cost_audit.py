"""Check data coverage and cost sensitivity only, without using inventory labels."""
from datetime import datetime, timedelta

from .config import Settings
from .inventory_study import measure
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import NY
from .timeutils import utc_now


def audit(broker,market,now):
    anchor = datetime(2026,12,9,10,46,tzinfo=NY)
    for index in range(8):
        entry = anchor-timedelta(days=7*index)
        try:
            row = measure(dict(entry=entry.isoformat()),broker,market,now)
        except ValueError as exc:
            if str(exc)!='Missing or unordered endpoint bars':
                raise
            yield dict(day=str(entry.date()),status='missing_endpoint')
            continue
        if not row or row['status']!='measured':
            raise ValueError('Expected completed market session')
        dbc,spy = row['prices']['DBC'],row['prices']['SPY']
        gross = dbc['close']/dbc['open']-spy['close']/spy['open']
        yield dict(day=str(entry.date()),status='measured',gross=gross,net=row['excess'],
                   reversed=gross*row['excess']<0)


if __name__=='__main__':
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    for result in audit(AlpacaPaperBroker(*auth),AlpacaMarketData(*auth,'sip'),utc_now()):
        print(result,flush=True)
