from __future__ import annotations

from datetime import datetime
import json
import urllib.parse
import urllib.request

from ..timeutils import parse_timestamp


class AlpacaMarketData:
    """Read-only Alpaca market-data client.

    This adapter intentionally knows only the data host and exposes no trading API.
    """

    name = "Alpaca market data"
    BASE_URL = "https://data.alpaca.markets"

    def __init__(self, api_key: str, secret_key: str, feed: str = "iex", timeout: int = 15) -> None:
        if not api_key or not secret_key:
            raise ValueError("Alpaca market-data credentials are required")
        self.api_key = api_key
        self.secret_key = secret_key
        self.feed = feed
        self.timeout = timeout

    def latest_trade(self, symbol: str) -> tuple[float, datetime]:
        safe_symbol = urllib.parse.quote(symbol.upper(), safe="")
        query = urllib.parse.urlencode({"feed": self.feed})
        payload = self._get(f"/v2/stocks/{safe_symbol}/trades/latest?{query}")
        trade = payload.get("trade") or {}
        price = float(trade["p"])
        observed_at = parse_timestamp(trade.get("t"))
        if observed_at is None:
            raise ValueError("Alpaca trade lacked a timezone-aware timestamp")
        return price, observed_at

    def corporate_actions(self, symbols, start, end):
        query = dict(symbols=','.join(sorted(set(symbols))), start=start, end=end, limit=1000)
        seen = set()
        while True:
            page = self._get('/v1/corporate-actions?' + urllib.parse.urlencode(query))
            for kind, rows in page['corporate_actions'].items():
                for row in rows:
                    yield kind, row
            token = page.get('next_page_token')
            if not token:
                return
            if token in seen:
                raise ValueError('Corporate action pagination did not advance')
            seen.add(token)
            query['page_token'] = token

    def daily_bars(self, symbol: str, start: str, end: str) -> list[dict]:
        """Dividend/split adjusted daily bars for benchmark return measurement."""
        return self._bars(symbol, start, end, "1Day", "all")

    def daily_bars_batch(self, symbols, start: str, end: str) -> dict[str, list[dict]]:
        """Fetch the same adjusted daily history for all trial symbols in one paged query."""
        return self._adjusted_batch(symbols, start, end, '1Day')

    def adjusted_minutes_batch(self, symbols, start: str, end: str) -> dict[str, list[dict]]:
        return self._adjusted_batch(symbols, start, end, '1Min')

    def _adjusted_batch(self, symbols, start, end, timeframe):
        bars = {symbol: [] for symbol in symbols}
        query = dict(symbols=','.join(bars), timeframe=timeframe, start=start, end=end,
                     adjustment='all', feed=self.feed, sort='asc', limit=10000)
        seen = set()
        while True:
            page = self._get('/v2/stocks/bars?' + urllib.parse.urlencode(query))
            for symbol, rows in page['bars'].items():
                if symbol not in bars or not isinstance(rows, list):
                    raise ValueError('unexpected adjusted bar response')
                bars[symbol].extend(rows)
            token = page.get('next_page_token')
            if not token:
                if not bars or not all(bars.values()):
                    raise ValueError('missing adjusted history for requested symbol')
                return bars
            if token in seen:
                raise ValueError('adjusted bar pagination did not advance')
            seen.add(token)
            query['page_token'] = token

    def minute_bars(self, symbol: str, start: str, end: str) -> list[dict]:
        """Raw minute bars; callers preserve bar timestamps and completion time."""
        return self._bars(symbol, start, end, "1Min", "raw")

    def _bars(self, symbol: str, start: str, end: str, timeframe: str, adjustment: str) -> list[dict]:
        path = f"/v2/stocks/{urllib.parse.quote(symbol.upper(), safe='')}/bars"
        query = {"timeframe": timeframe, "start": start, "end": end,
                 "adjustment": adjustment, "feed": self.feed, "sort": "asc", "limit": 10000}
        bars = []
        seen = set()
        while True:
            payload = self._get(path + "?" + urllib.parse.urlencode(query))
            bars.extend(payload.get("bars") or [])
            token = payload.get("next_page_token")
            if not token:
                return bars
            if token in seen:
                raise ValueError("bar pagination did not advance")
            seen.add(token)
            query["page_token"] = token

    def latest_quote(self, symbol: str) -> tuple[float, float, datetime]:
        safe_symbol = urllib.parse.quote(symbol.upper(), safe="")
        query = urllib.parse.urlencode({"feed": self.feed})
        payload = self._get(f"/v2/stocks/{safe_symbol}/quotes/latest?{query}")
        quote = payload.get("quote") or {}
        bid, ask = float(quote["bp"]), float(quote["ap"])
        observed_at = parse_timestamp(quote.get("t"))
        if observed_at is None:
            raise ValueError("Alpaca quote lacked a timezone-aware timestamp")
        if bid <= 0 or ask <= 0 or ask < bid:
            raise ValueError("Alpaca quote contained an invalid market")
        return bid, ask, observed_at

    def _get(self, path: str) -> dict:
        request = urllib.request.Request(
            f"{self.BASE_URL}{path}",
            headers={"APCA-API-KEY-ID": self.api_key, "APCA-API-SECRET-KEY": self.secret_key, "Accept": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            return json.loads(response.read().decode("utf-8"))
