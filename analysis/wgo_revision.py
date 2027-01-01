"""Match fiscal-year revenue and diluted EPS ranges in WGO earnings releases."""
from decimal import Decimal
import re
from analysis.eight_k_results import archive, main as scan

KEYS = ("0001628280-26-066605", "0001628280-26-080245")
METRICS = {"revenue_bn":"Consolidated net revenues", "reported_eps":"Reported earnings per diluted share",
           "adjusted_eps":"Adjusted earnings per diluted share"}


def ranges(text):
    headers = list(re.finditer(r"(?:in Fiscal|updates its Fiscal) (20\d\d) (?:the Company expects|financial guidance as follows):",text))
    if len(headers) != 1:
        raise ValueError("Missing or ambiguous fiscal period")
    header, = headers
    section = text[header.end():].splitlines()
    block = " ".join(" ".join(section[:8]).split())
    result = {}
    for metric, label in METRICS.items():
        unit = " billion" if metric == "revenue_bn" else ""
        matches = re.findall(re.escape(label)+r" in the range of \$(\d+\.\d+) to \$(\d+\.\d+)"+unit+r"(?=[;(]|$)", block)
        if len(matches) != 1:
            raise ValueError("Missing or ambiguous "+metric)
        low, high = map(Decimal, matches[0])
        if not 0 < low <= high:
            raise ValueError("Invalid bounds")
        result[metric] = (low+high)/2
    return header[1],result


def changes(before, after):
    year, old = ranges(before)
    new_year, new = ranges(after)
    if year != new_year:
        raise ValueError("Mismatched fiscal periods")
    return {k: (old[k],new[k],round(100*(new[k]/old[k]-1),2)) for k in METRICS}


if __name__ == "__main__":
    scan()
    releases = [archive(k,107687) for k in KEYS]
    print(changes(*(r["exhibits"][0]["text"] for r in releases)))
