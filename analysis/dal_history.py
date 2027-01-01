"""Reconcile Berkshire's prior DAL 13G/A, opening Form 3 and registered Form 4."""
from decimal import Decimal
from xml.etree import ElementTree
import re

from analysis.form4_recover import fetch, Settings, sha256, Path, sleep
from finance_ai.dal_report import DOCUMENT
from finance_ai.afternoon_breadth import load

DOCS = {
    "0001193125-26-464189":"55f4b2bb7498e7f0e2c60604596642765c75c098a5d5beb66ac801703d15bfea",
    "0001193125-26-503583":"d78adfb8d2bc5a2f01d1922f1463bea6c4eb1843c95cf4667886f66e44796568",
    "0001193125-26-503585":DOCUMENT,
}


def document(key):
    path = Path("research_runs")/(key+".txt")
    if not path.exists():
        sleep(.7)
        raw = fetch("edgar/data/27904/"+path.name,Settings.from_env().user_agent,3000000)
    else:
        raw = path.read_bytes()
    if sha256(raw).hexdigest()!=DOCS[key]:
        raise ValueError("Filing changed")
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(raw)
    xml = ElementTree.fromstring(re.findall(rb"<XML>(.*?)</XML>",raw,re.S)[0].strip())
    for node in xml.iter():
        node.tag = node.tag.split("}")[-1]
    if xml.findtext(".//issuerCik")!="0000027904":
        raise ValueError("Different issuer")
    return xml


def reconcile(opening, transactions):
    balance = opening
    total = Decimal(0)
    daily = {}
    for row in transactions:
        if (row.findtext("transactionCoding/transactionCode")!="P" or
                row.findtext("transactionAmounts/transactionAcquiredDisposedCode/value")!="A" or
                row.findtext("ownershipNature/directOrIndirectOwnership/value")!="I" or
                row.findtext("securityTitle/value")!="Common Stock"):
            raise ValueError("Unexpected transaction")
        day = row.findtext("transactionDate/value")
        shares = int(row.findtext("transactionAmounts/transactionShares/value"))
        price = Decimal(row.findtext("transactionAmounts/transactionPricePerShare/value"))
        balance += shares
        if shares<=0 or price<=0 or balance!=int(row.findtext("postTransactionAmounts/sharesOwnedFollowingTransaction/value")):
            raise ValueError("Balance mismatch")
        total += shares*price
        daily[day] = daily.get(day,0)+shares
    if not daily:
        raise ValueError("No purchases")
    return balance, total, daily


def main():
    prior, initial, trades = map(document,DOCS)
    owner, = [r for r in prior.iter("coverPageHeaderReportingPersonDetails")
              if r.findtext("reportingPersonName")=="Berkshire Hathaway Inc."]
    baseline = Decimal(owner.findtext("reportingPersonBeneficiallyOwnedAggregateNumberOfShares"))
    if any(r.findtext(".//rptOwnerCik")!="0001067983" for r in (initial,trades)):
        raise ValueError("Different owner")
    holding, = initial.findall(".//nonDerivativeHolding")
    opening = int(holding.findtext("postTransactionAmounts/sharesOwnedFollowingTransaction/value"))
    closing, cost, daily = reconcile(opening,trades.findall(".//nonDerivativeTransaction"))
    plan = load(Path("analysis/dal_owner_registration.json"))["plan"]
    if cost!=Decimal(plan["value"]) or plan["document"]!=DOCUMENT:
        raise ValueError("Registered notional mismatch")
    print("Prior",baseline,"opening",opening,"unattributed change",opening-baseline)
    print("Form 4",daily,closing-opening,cost,"closing",closing,"increase %",round(100*(closing/opening-1),3))


if __name__=="__main__":
    main()
