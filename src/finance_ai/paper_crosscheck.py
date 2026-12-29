"""Read-only paper broker cross-check, separate from synchronized trial marks."""
import json
from decimal import Decimal
from datetime import timedelta
from .timeutils import parse_timestamp, utc_now


def number(value):
    x = Decimal(str(value))
    if not x.is_finite():
        raise ValueError("Invalid broker amount")
    return x


def check(snapshot, broker, db=None):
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
    prices = {}
    for pos in broker.positions():
        symbol = pos["symbol"]
        if symbol in symbols:
            if symbol in positions:
                raise ValueError("Duplicate position")
            positions[symbol] = number(pos["qty"])
            prices[symbol] = pos.get("current_price")
    received = utc_now()
    pending = [o["symbol"] for o in broker.open_orders() if o["symbol"] in symbols]
    rows = []
    for symbol in sorted(symbols):
        local = expected.get(symbol,Decimal(0))
        actual = positions.get(symbol,Decimal(0))
        rows.append({"Symbol":symbol,"Trial shares":str(local),"Account shares":str(actual),
                     "Open orders":pending.count(symbol),"Match":abs(local-actual)<Decimal("0.000000001")})
    ok = not pending and all(r["Match"] for r in fills+rows)
    result = dict(ok=ok,fills=fills,positions=rows,checked=utc_now().isoformat())
    if ok and db is not None:
        try:
            result["prices"] = explain(snapshot,db,prices,received)
        except Exception:
            result["prices"] = []
    return result


def explain(snapshot,db,prices,received):
    report = snapshot["report"]
    stamp = report["latest_mark_at"]
    with db.connect() as conn:
        saved = conn.execute(
            "SELECT payload_json,strategy_equity,control_equity FROM paper_trial_marks "
            "WHERE trial_id=? AND observed_at=?", (report["trial_id"],stamp)).fetchone()
    if not saved:
        return []
    payload = json.loads(saved[0])
    if payload["books"]!=report["books"]:
        return []
    rows = []
    for leg,equity in zip(("strategy","control"),saved[1:]):
        book = payload["books"][leg]
        total = number(book["cash"])
        for symbol,shares in book["positions"].items():
            quote = payload["quotes"][symbol]
            mid = number(quote["mid"])
            price = number(prices[symbol])
            qty = number(shares)
            seen = parse_timestamp(quote["observed_at"])
            if min(price,mid,qty)<=0 or not seen or seen>received:
                return []
            total += mid*qty
            rows.append({"Leg":leg,"Symbol":symbol,"Trial midpoint ($)":float(mid),
                         "Account price ($)":float(price),"Value change ($)":round(float((price-mid)*qty),4),
                         "Quote UTC":seen.isoformat(),"Account read UTC":received.isoformat()})
        if abs(total-number(equity))>Decimal("0.000001"):
            return []
    return rows
