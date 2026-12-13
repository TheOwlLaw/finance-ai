from __future__ import annotations

from datetime import datetime
import json

from ..long_term import PointInTimeFact
from ..timeutils import parse_timestamp
from .feeds import fetch_bytes


class SecCompanyFactsAdapter:
    name = "SEC Company Facts"
    BASE_URL = "https://data.sec.gov/api/xbrl/companyfacts"

    def __init__(self, user_agent: str) -> None:
        self.user_agent = user_agent

    def fetch(self, cik: str, symbol: str) -> list[PointInTimeFact]:
        normalized = str(cik).lstrip("0").zfill(10)
        payload = fetch_bytes(f"{self.BASE_URL}/CIK{normalized}.json", self.user_agent,
                              accept="application/json")
        return self.parse(payload, symbol)

    @staticmethod
    def parse(payload: bytes, symbol: str) -> list[PointInTimeFact]:
        data = json.loads(payload)
        us_gaap = data.get("facts", {}).get("us-gaap", {})
        series = {}
        aliases = {
            "revenue": ("USD", ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues")),
            "gross_profit": ("USD", ("GrossProfit",)),
            "operating_income": ("USD", ("OperatingIncomeLoss",)),
            "net_income": ("USD", ("NetIncomeLoss", "ProfitLoss")),
            "operating_cash": ("USD", ("NetCashProvidedByUsedInOperatingActivities",)),
            "capex": ("USD", ("PaymentsToAcquirePropertyPlantAndEquipment",)),
            "cash": ("USD", ("CashAndCashEquivalentsAtCarryingValue",)),
            "debt": ("USD", ("LongTermDebtAndFinanceLeaseObligationsCurrent", "LongTermDebtCurrent")),
            "current_assets": ("USD", ("AssetsCurrent",)),
            "current_liabilities": ("USD", ("LiabilitiesCurrent",)),
            "assets": ("USD", ("Assets",)),
            "equity": ("USD", ("StockholdersEquity",)),
            "stock_compensation": ("USD", ("ShareBasedCompensation",)),
            "shares": ("shares", ("WeightedAverageNumberOfDilutedSharesOutstanding",)),
        }
        for name, (unit, concepts) in aliases.items():
            units = next((us_gaap[concept].get("units", {}).get(unit, []) for concept in concepts if concept in us_gaap), [])
            for row in units:
                filed = parse_timestamp(row.get("filed") + "T00:00:00+00:00") if row.get("filed") else None
                end = parse_timestamp(row.get("end") + "T00:00:00+00:00") if row.get("end") else None
                accession = row.get("accn")
                if filed and end and accession and row.get("val") is not None and row.get("fp") == "FY":
                    series.setdefault((end, accession), {})[name] = float(row["val"])
                    series[(end, accession)]["filed"] = filed
        ordered = sorted(series.items())
        facts = []
        previous: dict[str, float] = {}
        for (period_end, accession), values in ordered:
            revenue = values.get("revenue")
            metrics = {}
            if revenue and previous.get("revenue"):
                metrics["revenue_growth"] = revenue / previous["revenue"] - 1
            if values.get("net_income") is not None and previous.get("net_income") not in {None, 0}:
                metrics["eps_growth"] = values["net_income"] / previous["net_income"] - 1
            if revenue and values.get("operating_income") is not None:
                metrics["operating_margin"] = values["operating_income"] / revenue
            if revenue and values.get("gross_profit") is not None:
                metrics["gross_margin"] = values["gross_profit"] / revenue
            if revenue and values.get("net_income") is not None:
                metrics["net_margin"] = values["net_income"] / revenue
            if revenue and values.get("operating_cash") is not None and values.get("capex") is not None:
                free_cash_flow = values["operating_cash"] - values["capex"]
                metrics["free_cash_flow_margin"] = free_cash_flow / revenue
                metrics["capex_intensity"] = values["capex"] / revenue
                if previous.get("free_cash_flow") not in {None, 0}:
                    metrics["free_cash_flow_growth"] = free_cash_flow / previous["free_cash_flow"] - 1
                if values.get("net_income") not in {None, 0}:
                    metrics["free_cash_flow_conversion"] = free_cash_flow / values["net_income"]
                values["free_cash_flow"] = free_cash_flow
            if values.get("current_liabilities") not in {None, 0} and values.get("current_assets") is not None:
                metrics["current_ratio"] = values["current_assets"] / values["current_liabilities"]
            if revenue and values.get("debt") is not None:
                metrics["net_debt_to_revenue"] = (values["debt"] - values.get("cash", 0)) / revenue
            if values.get("equity") not in {None, 0} and values.get("net_income") is not None:
                metrics["return_on_equity"] = values["net_income"] / values["equity"]
            if values.get("assets") not in {None, 0}:
                if revenue:
                    metrics["asset_turnover"] = revenue / values["assets"]
                if values.get("net_income") is not None and values.get("operating_cash") is not None:
                    metrics["accruals_ratio"] = (values["net_income"] - values["operating_cash"]) / values["assets"]
            if revenue and values.get("stock_compensation") is not None:
                metrics["stock_compensation_to_revenue"] = values["stock_compensation"] / revenue
            if values.get("shares") and previous.get("shares"):
                metrics["share_dilution"] = values["shares"] / previous["shares"] - 1
            for metric, value in metrics.items():
                facts.append(PointInTimeFact(symbol.upper(), metric, value, period_end, values["filed"], accession))
            previous.update({key: value for key, value in values.items() if key != "filed"})
        return facts
