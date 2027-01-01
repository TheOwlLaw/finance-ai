"""Compare afternoon trades with continuous exposure on the same archived quotes."""
from finance_ai.afternoon_history import ROOT, load, verify
from finance_ai.afternoon_report import check_quotes, at, FUNDS


def replay(rows,bps=10):
    dates = [r["day"] for r in rows]
    if not rows or dates!=sorted(set(dates)) or not 0<=bps<10000:
        raise ValueError("Invalid dates or fees")
    for r in rows:
        if r["status"]!="measured" or r["target"] not in ("RSP","QQQ"):
            raise ValueError("Incomplete sample")
        check_quotes(r["entry"],at(r["day"],"13:00"))
        check_quotes(r["exit"],at(r["day"],"15:50"))
    fee = bps/10000
    def simulate(policy):
        held = None
        wealth = 1.
        fills = 0
        for i,r in enumerate(rows):
            pick = "SPY" if policy=="Daily SPY" else policy if policy in FUNDS else r["target"]
            after = "SPY" if policy=="SPY between" else None if policy in ("Daily","Daily SPY") else pick
            if i==len(rows)-1:
                after = None
            for prices,target in ((r["entry"],pick),(r["exit"],after)):
                if held==target:
                    continue
                if held:
                    wealth *= prices[held]["bid"]*(1-fee)
                    fills += 1
                if target:
                    wealth /= prices[target]["ask"]*(1+fee)
                    fills += 1
                held = target
        return wealth,fills
    spy,_ = simulate("SPY")
    result = []
    for policy in ("Daily","Daily SPY","Hold until change","SPY between",*FUNDS):
        wealth,fills = simulate(policy)
        result.append(dict(policy=policy,fills=fills,return_pct=100*(wealth-1),gap_pp=100*(wealth-spy)))
    return result


def attribution(rows,bps=10):
    """Exact mean compound wealth across assignments with identical fund counts."""
    daily,spy,*_ = replay(rows,bps)
    n = len(rows)
    k = sum(r["target"]=="QQQ" for r in rows)
    factor = (10000-bps)/(10000+bps)
    # For j QQQ choices in i days, the last day is QQQ with probability j/i.
    previous = [1.]
    fixed = equal = 1.
    for i,r in enumerate(rows,1):
        def growth(s):
            return factor*r["exit"][s]["bid"]/r["entry"][s]["ask"]
        q,a = growth("QQQ"),growth("RSP")
        fixed *= (k*q+(n-k)*a)/n
        equal *= (q+a)/2
        current = []
        for j in range(min(i,k)+1):
            with_q = j*q*previous[j-1] if j else 0.
            with_a = (i-j)*a*previous[j] if j<i else 0.
            current.append((with_q+with_a)/i)
        previous = current
    reference = 100*(previous[k]-1)
    return dict(qqq=k,rsp=n-k,timing=daily["return_pct"]-reference,
                allocation=reference-spy["return_pct"],schedule=spy["gap_pp"],
                fixed_gap=daily["return_pct"]-100*(fixed-1),
                equal_gap=daily["return_pct"]-100*(equal-1))


def historical():
    rows = []
    for p in sorted(ROOT.glob("????-??-??.json")):
        row = load(p)
        verify(row,p.stem)
        rows.append(row)
    if len(rows)!=63 or rows[0]["day"]!="2026-09-17" or rows[-1]["day"]!="2026-12-16":
        raise ValueError("Expected 63 sessions")
    return rows


def forward(root,calendar,now):
    from finance_ai.afternoon_report import ROOT as folder,describe
    from finance_ai.afternoon_breadth import digest
    fixed = [[s[k] for k in ("date","open","close")] for s in calendar if "2026-12-29"<=s["date"]<="2027-01-28"]
    if digest(fixed)!="f9a3ed2617eaaa59c15087b529a90a05cf99204f91ea38b749668c99e2af823f":
        raise ValueError("Changed session schedule")
    dates = [s["date"] for s in calendar]
    if dates!=sorted(set(dates)) or "2026-12-29" not in dates:
        raise ValueError("Unexpected calendar")
    rows = []
    for session in calendar:
        day = session["date"]
        if day<"2026-12-29" or day>"2027-01-28" or now<at(day,"16:06"):
            continue
        if session["open"]!="09:30" or session["close"]!="16:00":
            continue
        path = root/folder/(day+".json")
        out = path.with_suffix(".score.json")
        if not path.exists() or not out.exists():
            return dict(status="Missing forecast or quotes for "+day)
        call,score = load(path),load(out)
        verified = describe(day,call,score,now)
        if verified["Status"]!="Measured":
            return dict(status="Unmeasured session on "+day)
        rows.append(dict(day=day,status="measured",target=verified["Pick"],
                         entry=score["first"],exit=score["last"]))
    if not rows:
        return dict(status="Awaiting the December 29 close")
    return dict(status="measured",sessions=len(rows),through=rows[-1]["day"],results=replay(rows),parts=attribution(rows))


if __name__=="__main__":
    rows = historical()
    for fee in (0,10):
        for sample in [rows]+[rows[i:i+21] for i in range(0,63,21)]:
            print(fee,len(sample),[(r["policy"],r["fills"],round(r["gap_pp"],3)) for r in replay(sample,fee)])
