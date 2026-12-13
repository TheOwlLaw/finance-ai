from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request


class AlpacaPaperError(RuntimeError):
    def __init__(self, status: int, detail: str):
        super().__init__(f"Alpaca paper request failed ({status}): {detail}")
        self.status = status


class AlpacaPaperBroker:
    """Minimal Alpaca paper broker. The production trading host is never configurable."""

    name = "Alpaca paper"
    BASE_URL = "https://paper-api.alpaca.markets"

    def __init__(self, api_key: str, secret_key: str, timeout: int = 15) -> None:
        if not api_key or not secret_key:
            raise ValueError("Alpaca paper credentials are required")
        self.api_key = api_key
        self.secret_key = secret_key
        self.timeout = timeout

    def account(self) -> dict:
        account = self._request("GET", "/v2/account")
        if not bool(account.get("account_blocked", False)) and account.get("status") != "ACTIVE":
            raise ValueError("paper account is not active")
        return account

    def clock(self) -> dict:
        return self._request("GET", "/v2/clock")

    def calendar(self, start: str, end: str) -> list[dict]:
        return self._request('GET', '/v2/calendar?' + urllib.parse.urlencode({'start':start,'end':end}))

    def order_by_client_id(self, client_order_id: str) -> dict | None:
        try:
            return self._request('GET', '/v2/orders:by_client_order_id?' + urllib.parse.urlencode({'client_order_id':client_order_id}))
        except AlpacaPaperError as exc:
            if exc.status == 404:
                return None
            raise

    def portfolio_history(self, period: str = "1M") -> dict:
        query = urllib.parse.urlencode({"period": period, "timeframe": "1D", "cashflow_types": "ALL"})
        return self._request("GET", f"/v2/account/portfolio/history?{query}")

    def account_activities(self, after: str, until: str) -> list[dict]:
        """Read every page; a truncated activity ledger cannot verify cash flows."""
        result = []
        token = None
        seen = set()
        while True:
            query = {"after": after, "until": until, "direction": "asc", "page_size": 100}
            if token:
                query["page_token"] = token
            page = self._request("GET", "/v2/account/activities?" + urllib.parse.urlencode(query))
            if not isinstance(page, list):
                raise ValueError("invalid activity response")
            result.extend(page)
            if len(page) < 100:
                return result
            token = page[-1].get("id")
            if not token or token in seen:
                raise ValueError("activity pagination did not advance")
            seen.add(token)

    def asset(self, symbol: str) -> dict:
        return self._request("GET", f"/v2/assets/{urllib.parse.quote(symbol.upper(), safe='')}")

    def positions(self) -> list[dict]:
        return self._request("GET", "/v2/positions")

    def open_orders(self) -> list[dict]:
        return self._request("GET", "/v2/orders?status=open&limit=500")

    def recent_orders(self) -> list[dict]:
        return self._request("GET", "/v2/orders?status=all&limit=500&direction=desc")

    def submit_market_notional(self, symbol: str, side: str, notional: float, client_order_id: str) -> dict:
        return self._request("POST", "/v2/orders", {
            "symbol": symbol.upper(), "side": side, "type": "market", "time_in_force": "day",
            "notional": f"{notional:.2f}", "client_order_id": client_order_id,
        })

    def cancel_order(self, broker_order_id: str) -> None:
        self._request("DELETE", f"/v2/orders/{urllib.parse.quote(broker_order_id, safe='')}")

    def submit_market_quantity(self, symbol: str, side: str, quantity: str, client_order_id: str) -> dict:
        return self._request('POST','/v2/orders',{'symbol':symbol.upper(),'side':side,'type':'market',
            'time_in_force':'day','qty':quantity,'client_order_id':client_order_id})

    def close_position(self, symbol: str) -> dict:
        """Liquidate one position on the hard-coded Alpaca paper endpoint."""
        return self._request("DELETE", f"/v2/positions/{urllib.parse.quote(symbol.upper(), safe='')}")

    def _request(self, method: str, path: str, body: dict | None = None):
        payload = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(f"{self.BASE_URL}{path}", data=payload, method=method, headers={
            "APCA-API-KEY-ID": self.api_key,
            "APCA-API-SECRET-KEY": self.secret_key,
            "Accept": "application/json",
            "Content-Type": "application/json",
        })
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                content = response.read()
                return json.loads(content.decode("utf-8")) if content else {}
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            raise AlpacaPaperError(exc.code, detail) from exc
