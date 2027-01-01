"""One-time discovery audit. Never backdate a signal to an article timestamp."""
from collections import Counter, defaultdict
from pathlib import Path
import re
from analysis.direct_buy import attributed, DOUBT
from analysis.statement_hour_pairs import news_sources, Settings, load, publish, utc_now, parse_timestamp
from finance_ai.official_statements import COMPANY, TICKERS, reports

CACHE = Path("research_runs/official-intent-dec29.json")
QUERIES = {
    "direct": '(Trump OR senator OR representative OR "Sen." OR "Rep.") '
              '("recommends buying" OR "investors to buy" OR "investors should buy") (stock OR shares) when:30d',
    "broad": 'intitle:Trump "buy" "stock" when:30d',
    "stake": 'intitle:Trump ("government stake" OR "government to buy" OR "government investment") when:30d',
}
PROPOSAL = re.compile(
    rf"^(?:President )?(?:Donald )?Trump wants the (?:U[.]S[.] )?government to buy "
    rf"(?P<issuer>{COMPANY}) (?:shares|stock)(?:[.]|$)",re.I)


def proposal(title):
    text = " ".join(title.split())
    match = PROPOSAL.match(text.split(" - ",1)[0])
    if match and not DOUBT.search(text):
        return dict(symbol=TICKERS[match["issuer"].casefold()])


def audit(rows):
    unique = defaultdict(set)
    for row in rows:
        key = " ".join(row["title"].split(" - ",1)[0].casefold().split())

        title = row["title"]
        if attributed(title,row["url"]):
            unique[key].add("direct")
        elif proposal(title):
            unique[key].add("proposal")
        elif "?" in title:
            unique[key].add("question")
        else:
            unique[key].add("other")
    counts = Counter(next(iter(labels)) if len(labels)==1 else "ambiguous" for labels in unique.values())
    return len(rows),len(unique),dict(counts)


def collect():
    if not CACHE.exists():
        adapter = news_sources(Settings.from_env().user_agent)[1]
        samples = {}
        for name,query in QUERIES.items():
            adapter.query = query
            rows = adapter._fetch_rss_fallback(RuntimeError())
            samples[name] = [dict(title=r.title,url=r.canonical_url,
                                  received=r.retrieved_at.isoformat(),
                                  published=r.published_at.isoformat() if r.published_at else None) for r in rows]
        publish(CACHE,dict(queries=QUERIES,samples=samples,end=utc_now().isoformat()))
    data = load(CACHE)
    if data["queries"]!=QUERIES or parse_timestamp(data["end"])>utc_now():
        raise ValueError("Unexpected audit sample")
    return data["samples"]


if __name__=="__main__":
    samples = collect()
    for name in QUERIES:
        rows = samples[name]
        print(name,audit(rows))
    print("combined",audit(sum(samples.values(),[])))
    print("archive proposal URLs",len(reports(Settings.from_env(Path.cwd()).database_path,proposal)))
