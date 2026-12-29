"""First-session closing reference from settled paper fills and delayed SIP quotes."""
from datetime import timedelta
from math import isfinite
from pathlib import Path
from time import sleep
import sys
import json

from analysis.forecast_watch import publish
from finance_ai.afternoon_breadth import load
from finance_ai.config import Settings
from finance_ai.inventory_quotes import boundary, MissingQuote
from finance_ai.leadership_forward import stamp
from finance_ai.paper_trial import TERMINAL
from finance_ai.storage import Database
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import parse_timestamp, utc_now
from finance_ai.trial_ledger import calculate_books, read_trial_snapshot
from finance_ai.trial_qqq import midpoint, DELAY

TRIAL = "momentum-forward-paper-v1"
ROOT = Path("research_runs/trial-first-close-v1")


def completion(order, opening, cutoff):
    """The first partial fill time cannot establish the final quantity."""
    field = {"filled":"filled_at", "canceled":"canceled_at", "expired":"expired_at"}.get(order["status"])
    if not field or not order.get("raw_json"):
        return None
    broker = json.loads(order["raw_json"])
    if (any(broker.get(k)!=order[k] for k in ("symbol","side","client_order_id","status"))
            or not broker.get("id") or broker["id"]!=order["broker_order_id"]
            or any(float(broker.get(k) or 0)!=float(order[k]) for k in ("filled_qty","filled_avg_price"))):
        raise ValueError("Inconsistent terminal order evidence")
    first = parse_timestamp(order["filled_at"])
    terminal = parse_timestamp(broker.get(field) or order.get("updated_at"))
    if not first or not terminal or not opening<=first<=terminal<cutoff:
        return None
    return terminal.isoformat()


def cash_effect(books,equity,budget):
    """Scale invested capital including fees, holding observed fill prices fixed."""
    rows = []
    for leg,label in (("strategy","Strategy"),("control","SPY")):
        cash = books[leg]["cash"]
        spent = budget-cash
        if not all(isfinite(x) for x in (budget,cash,equity[leg])) or not 0<spent<=budget+.02:
            raise ValueError("Invalid first-session allocation")
        actual = 100*(equity[leg]-budget)/budget
        full = 100*(equity[leg]-budget)/spent
        rows.append({"Allocation":label,"Cash ($)":cash,"Deployed (%)":100*spent/budget,
                     "Actual (%)":actual,"Fully invested (%)":full,"Cash effect (pp)":actual-full})
    full_gap = rows[0]["Fully invested (%)"]-rows[1]["Fully invested (%)"]
    change = rows[0]["Cash effect (pp)"]-rows[1]["Cash effect (pp)"]
    actual_gap = 100*(equity["strategy"]-equity["control"])/budget
    if abs(full_gap+change-actual_gap)>1e-8:
        raise ValueError("Cash difference does not reconcile")
    return dict(rows=rows,full_gap=full_gap,change=change,
                reversal=min(actual_gap,full_gap)<-1e-10 and max(actual_gap,full_gap)>1e-10)


ROTATION_PIN = "bf05b83c1f11762f7caddacf2fb11e9af85eef744c6c52c8b935f5ef8321abb6"


def distributions(root,key,now,due,market,fills,plan,last,gap):
    """Replay provider evidence against only the verified initial holdings."""
    from finance_ai.trial_distributions import calculate
    folder = root/"research_runs/dbc-rotation-actions-v1"/key
    path = folder/(now.date().isoformat()+".json")
    sample = dict(orders=fills,plan=plan,marks=[dict(execution_session=last)],
                  report=dict(comparison_status="measured",excess_return=gap/100))
    if market is not None and not path.exists():
        if market.feed!="sip":
            raise ValueError("Unexpected feed")
        actions = []
        def capture(*args):
            actions.extend([kind,row] for kind,row in market.corporate_actions(*args))
            return actions
        calculate(sample,capture)
        publish(path,dict(key=key,checked=now.isoformat(),actions=actions))
    latest = max(folder.glob("*.json"),default=None)
    if not latest:
        return None
    saved = load(latest)
    checked = parse_timestamp(saved["checked"])
    if (saved["key"]!=key or not due<=checked<=now or checked.date().isoformat()!=latest.stem):
        raise ValueError("Invalid distribution archive")
    result = calculate(sample,lambda *_:saved["actions"])
    if result["status"]!="provisional":
        return {"status":"corporate action requires review"}
    return dict(status="provisional",checked=saved["checked"],amounts=result["gross_accruals"],
                gap_pp=100*result["estimated_excess"])


def reference(root,snapshot,now,market=None,*,rotation=False):
    report = snapshot["report"]
    day = report.get("first_session")
    if rotation and day!="2026-12-29":
        if day or now>=parse_timestamp("2026-12-29T21:16Z"):
            return {"status":"December 29 paired entry not recorded"}
    if not day:
        return {"status":"waiting for entry"}
    calendar = load(root/"research_runs/initial-coverage-calendar.json")
    if calendar["trial"]!=TRIAL or calendar["armed"]!=report["armed_at"]:
        raise ValueError("Calendar mismatch")
    session, = [r for r in calendar["sessions"] if r["date"]==day]
    at = stamp(session,"close")-timedelta(seconds=5)
    cutoff = at
    last = day
    if rotation:
        sessions = [r for r in calendar["sessions"] if day<=r["date"]<="2027-01-28"]
        if digest(sessions)!=ROTATION_PIN:
            raise ValueError("Rotation calendar mismatch")
        last = sessions[-1]["date"]
        at = stamp(sessions[-1],"close")-timedelta(seconds=5)
    if now<cutoff+DELAY:
        return {"status":"waiting for delayed quotes"}
    plan = snapshot["plan"]
    fills = []
    for order in snapshot["orders"]:
        if order["execution_session"]>last:
            continue
        if order["status"] not in TERMINAL:
            return {"status":"awaiting reconciliation"}
        if not float(order["filled_qty"]):
            continue
        if rotation and (order["execution_session"]!=day or order["side"]!="buy"):
            return {"status":"opening holdings changed before session 21"}
        if (order["execution_session"]!=day or order["side"]!="buy"
                or not order["filled_at"] or not stamp(session,"open")<=parse_timestamp(order["filled_at"])<cutoff
                or not all(isfinite(float(order[k])) and float(order[k])>0 for k in ("filled_qty","filled_avg_price"))):
            return {"status":"unsupported fill history"}
        verified = completion(order,stamp(session,"open"),cutoff)
        if not verified:
            return {"status":"unverified completion time"}
        fills.append(dict(order,completion=verified))
    if len(fills)!=2 or {r["leg"] for r in fills}!={"strategy","control"}:
        return {"status":"no paired fills"}
    symbols = {r["leg"]:r["symbol"] for r in fills}
    if symbols["control"]!="SPY" or symbols["strategy"] not in plan["strategy"]["symbols"]:
        raise ValueError("Unexpected holdings")
    if rotation and symbols["strategy"]!="DBC":
        return {"status":"different opening selection"}
    if rotation and now<at+DELAY:
        return {"status":"paired entry verified, awaiting January 28 close"}
    books = calculate_books(plan,fills)
    limits = dict(max_age_seconds=plan["max_quote_age_seconds"],max_spread_bps=plan["max_spread_bps"],
                  max_skew_seconds=plan["max_mark_skew_seconds"])
    fields = ("status","completion","client_order_id","execution_session","leg","symbol","filled_at","filled_qty","filled_avg_price")
    identity = [{k:r[k] for k in fields} for r in sorted(fills,key=lambda r:r["leg"])]
    key = digest([TRIAL,report["armed_at"],at.isoformat(),plan,identity,"sip"])
    path = root/(Path("research_runs/dbc-rotation-close-v1") if rotation else ROOT)/(key+".json")
    if not path.exists() and market is not None:
        if market.feed!="sip":
            raise ValueError("Expected SIP")
        try:
            quotes = boundary(market,at,limits,sorted(set(symbols.values())))
        except MissingQuote:
            return {"status":"missing aligned quotes"}
        publish(path,dict(key=key,checked=now.isoformat(),quotes=quotes))
    if not path.exists():
        return {"status":"awaiting archive"}
    saved = load(path)
    if saved["key"]!=key or not at+DELAY<=parse_timestamp(saved["checked"])<=now:
        raise ValueError("Invalid closing archive")
    q = saved["quotes"]
    times = [parse_timestamp(q[s]["time"]) for s in symbols.values()]
    if (max(times)-min(times)).total_seconds()>limits["max_skew_seconds"]:
        raise ValueError("Misaligned quotes")
    marks = {s:midpoint(q[s],at,plan) for s in q}
    equity = {leg:books[leg]["cash"]+books[leg]["positions"][s]*marks[s]
              for leg,s in symbols.items()}
    result = dict(status="measured",session=day,at=at.isoformat(),equity=equity,marks=marks,
                allocation=cash_effect(books,equity,plan["initial_cash_each_leg"]),
                partial_legs=sorted(r["leg"] for r in fills if r["status"]!="filled"),
                gap_pp=100*(equity["strategy"]-equity["control"])/plan["initial_cash_each_leg"])
    if rotation:
        extra = distributions(root,key,now,at+DELAY,market,fills,plan,last,result["gap_pp"])
        if extra is None:
            return {"status":"awaiting corporate action check"}
        if extra["status"]!="provisional":
            return extra
        result["distributions"] = extra
    return result


def common_entry(root,orders,plan,now,market=None):
    """Both legs marked immediately before the earlier completion."""
    at = min(parse_timestamp(o["filled_at"]) for o in orders)
    symbols = sorted({o["symbol"] for o in orders})
    quotes = aligned_quotes(root,at,symbols,plan,now,market)
    if quotes is None:
        return None
    return {s:midpoint(quotes[s],at,plan) for s in symbols}


def aligned_quotes(root,at,symbols,plan,now,market):
    limits = dict(max_age_seconds=plan["max_quote_age_seconds"],
                  max_spread_bps=plan["max_spread_bps"],max_skew_seconds=plan["max_mark_skew_seconds"])
    key = digest(["sip",at.isoformat(),symbols,limits])
    path = root/"research_runs/first-paired-entry-v1"/(key+".json")
    if now<at+DELAY:
        return None
    if not path.exists() and market is not None:
        if market.feed!="sip":
            raise ValueError("Expected SIP")
        try:
            quotes = boundary(market,at,limits,symbols)
        except MissingQuote:
            return None
        publish(path,dict(key=key,checked=now.isoformat(),quotes=quotes))
    if not path.exists():
        return None
    data = load(path)
    quotes = data["quotes"]
    if (data["key"]!=key or sorted(quotes)!=symbols
            or not at+DELAY<=parse_timestamp(data["checked"])<=now):
        raise ValueError("Invalid common entry")
    times = [parse_timestamp(q["time"]) for q in quotes.values()]
    if (max(times)-min(times)).total_seconds()>limits["max_skew_seconds"]:
        raise ValueError("Entry quotes misaligned")
    for quote in quotes.values():
        midpoint(quote,at,plan)
    return quotes


def selector_quotes(root,snapshot,estimate,now,market=None):
    if estimate.get("status")!="measured" or estimate["session"]!="2026-12-29" or estimate["partial_legs"]:
        return []
    orders = [o for o in snapshot["orders"] if o["execution_session"]==estimate["session"]
              and o["status"]=="filled" and float(o["filled_qty"])>0]
    if len(orders)!=2 or {(o["leg"],o["symbol"],o["side"]) for o in orders}!={
            ("strategy","DBC","buy"),("control","SPY","buy")}:
        return []
    start = min(parse_timestamp(o["filled_at"]) for o in orders)
    symbols = ["DBC","QQQ","SPY"]
    plan = snapshot["plan"]
    entry = aligned_quotes(root,start,symbols,plan,now,market)
    if not entry:
        return []
    fee = plan["cost_bps_each_fill"]/10000
    results = []
    for end in ("2026-12-29T20:59:55Z","2027-01-28T20:59:55Z"):
        at = parse_timestamp(end)
        exit_quotes = aligned_quotes(root,at,symbols,plan,now,market)
        if exit_quotes:
            returns = {s:100*(exit_quotes[s]["bid"]*(1-fee)/(entry[s]["ask"]*(1+fee))-1)
                       for s in symbols}
            results.append({"Through":end[:10],"Entry UTC":start.isoformat(),
                            **{s+" (%)":v for s,v in returns.items()},
                            "QQQ vs SPY (pp)":returns["QQQ"]-returns["SPY"],
                            "QQQ vs DBC (pp)":returns["QQQ"]-returns["DBC"]})
    return results


def attribution(root,snapshot,estimate,now):
    """Reconcile dollar changes to the verified close using each leg's completion quote."""
    from finance_ai.trial_fill_sip import compare
    if estimate["status"]!="measured" or estimate["partial_legs"]:
        return []
    plan = snapshot["plan"]
    orders = [o for o in snapshot["orders"] if o["execution_session"]==estimate["session"]
              and o["status"]=="filled" and float(o["filled_qty"])>0]
    if len(orders)!=2 or {o["leg"] for o in orders}!={"strategy","control"}:
        raise ValueError("Mismatched first session")
    quotes = compare(root,dict(plan=plan,orders=orders),now,include_midpoint=True)
    if any(q["Status"]!="Measured" for q in quotes):
        return []
    shared = common_entry(root,orders,plan,now)
    parts = {}
    scale = 100/plan["initial_cash_each_leg"]
    for order,quote in zip(orders,quotes,strict=True):
        leg = order["leg"]
        qty = float(order["filled_qty"])
        fill = float(order["filled_avg_price"])
        mid = quote["midpoint"]
        close = estimate["marks"][order["symbol"]]
        moves = (qty*(close-mid),)
        if shared:
            start = shared[order["symbol"]]
            moves = (qty*(close-start),qty*(start-mid))
        parts[leg] = (*moves,qty*(mid-fill),-qty*fill*plan["cost_bps_each_fill"]/10000)
        error = sum(parts[leg])+plan["initial_cash_each_leg"]-estimate["equity"][leg]
        if not isfinite(error) or abs(error)>1e-8:
            raise ValueError("Unreconciled first session")
    labels = ("Market movement","Fill vs completion midpoint","Modeled entry costs")
    if shared:
        labels = ("Common market movement","Entry timing",*labels[1:])
    rows = [{"Component":name,"Strategy (pp)":a*scale,"SPY (pp)":b*scale,"Difference (pp)":(a-b)*scale}
            for name,a,b in zip(labels,parts["strategy"],parts["control"],strict=True)]
    if abs(sum(r["Difference (pp)"] for r in rows)-estimate["gap_pp"])>1e-8:
        raise ValueError("Unreconciled difference")
    return rows


def check(root):
    from finance_ai.providers.alpaca_data import AlpacaMarketData
    cfg = Settings.from_env(root)
    snap = read_trial_snapshot(Database(cfg.database_path),TRIAL)
    market = AlpacaMarketData(cfg.alpaca_api_key,cfg.alpaca_secret_key,feed="sip")
    now = utc_now()
    result = reference(root,snap,now,market)
    try:
        result["rotation"] = reference(root,snap,now,market,rotation=True)
    except Exception as exc:
        result["rotation"] = {"status":type(exc).__name__}
    if result["status"]=="measured" and not result["partial_legs"]:
        orders = [o for o in snap["orders"] if o["execution_session"]==result["session"]
                  and o["status"]=="filled" and float(o["filled_qty"])>0]
        if common_entry(root,orders,snap["plan"],now,market) is None:
            result["timing"] = "awaiting aligned quotes"
        try:
            result["selector"] = selector_quotes(root,snap,result,now,market)
        except Exception as exc:
            result["selector"] = type(exc).__name__
    return result


if __name__=="__main__":
    while utc_now()<parse_timestamp("2027-03-20T00:00Z"):
        interval = 600
        try:
            result = check(Path.cwd())
            print(utc_now(),result,flush=True)
            if result["status"]=="measured" and "timing" not in result:
                interval = 3600  # Recheck for ledger corrections without fetching cached quotes.
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now(),type(exc).__name__,flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(interval)
