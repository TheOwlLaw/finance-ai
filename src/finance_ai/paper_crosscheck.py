"""Read-only paper broker cross-check, separate from synchronized trial marks."""
from decimal import Decimal
from datetime import timedelta
from .timeutils import parse_timestamp, utc_now


def number(value):
    x = Decimal(str(value))
    if not x.is_finite():
        raise ValueError("Invalid broker amount")
    return x


def check(snapshot, broker):
    orders = snapshot["orders"]
    if not orders or any(o["status"]!="filled" for o in orders):
        raise ValueError("Requires settled fills")
    ids = [o["client_order_id"] for o in orders]
    if len(set(ids))!=len(ids):
        raise ValueError("Duplicate order")
    symbols = {o["symbol"] for o in orders}
    expected = {}
    for book in snapshot["report"]["books"].values():
        for symbol,qty in book["positions"].items():
            expected[symbol] = expected.get(symbol,Decimal(0))+number(qty)
    symbols.update(expected)
    fills = []
    for o in orders:
        actual = broker.order_by_client_id(o["client_order_id"])
        matches = (all(actual[k]==o[k] for k in ("client_order_id","symbol","side","status"))
                   and actual["id"]==o["broker_order_id"]
                   and all(number(actual[k])==number(o[k]) for k in ("filled_qty","filled_avg_price"))
                   and abs(parse_timestamp(actual["filled_at"])-parse_timestamp(o["filled_at"]))<=timedelta(microseconds=1))
        fills.append(dict(Symbol=o["symbol"],Leg=o["leg"],Session=o["execution_session"],
                          Side=o["side"],Shares=o["filled_qty"],Price=o["filled_avg_price"],Match=matches))
    positions = {}
    for pos in broker.positions():
        symbol = pos["symbol"]
        if symbol in symbols:
            if symbol in positions:
                raise ValueError("Duplicate position")
            positions[symbol] = number(pos["qty"])
    pending = [o["symbol"] for o in broker.open_orders() if o["symbol"] in symbols]
    rows = []
    for symbol in sorted(symbols):
        local = expected.get(symbol,Decimal(0))
        actual = positions.get(symbol,Decimal(0))
        rows.append({"Symbol":symbol,"Trial shares":str(local),"Account shares":str(actual),
                     "Open orders":pending.count(symbol),"Match":abs(local-actual)<Decimal("0.000000001")})
    ok = not pending and all(r["Match"] for r in fills+rows)
    return dict(ok=ok,fills=fills,positions=rows,checked=utc_now().isoformat())
