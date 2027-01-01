"""Frozen SEC-response cache and bounded historical submission-column assembly."""
from __future__ import annotations

from datetime import date
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.parse import urlsplit, urlencode

from .providers.feeds import fetch_bytes
from .timeutils import utc_now


class HistoricalFilingFetch:
    def __init__(self, directory: Path, filing_dates: list[str], max_history_files: int, fetch=fetch_bytes, request_interval=0.5):
        self.directory = Path(directory); self.directory.mkdir(parents=True, exist_ok=True)
        self.low, self.high = map(date.fromisoformat, filing_dates)
        if self.low > self.high or not 1 <= max_history_files <= 20:
            raise ValueError('invalid historical SEC fetch bounds')
        self.max_history_files, self.fetch = max_history_files, fetch
        if not 0.2 <= request_interval <= 60:
            raise ValueError('historical request cadence is too aggressive')
        self.request_interval, self.last_request = request_interval, None

    def raw(self, url, user_agent, **kwargs):
        parsed = urlsplit(url)
        if (parsed.scheme != 'https' or parsed.hostname not in ('www.sec.gov','data.sec.gov','efts.sec.gov')
                or parsed.fragment or (parsed.query and not (parsed.hostname=='efts.sec.gov' and parsed.path=='/LATEST/search-index'))):
            raise ValueError('historical cache accepts only canonical SEC URLs')
        key = hashlib.sha256(url.encode()).hexdigest()
        body, manifest = self.directory/(key+'.body'), self.directory/(key+'.json')
        if manifest.exists():
            saved = json.loads(manifest.read_text(encoding='utf-8'))
            payload = body.read_bytes()
            if saved['url'] != url or hashlib.sha256(payload).hexdigest() != saved['sha256']:
                raise ValueError('frozen SEC response cache failed integrity verification')
            return payload, saved
        if self.last_request is not None:
            time.sleep(max(0, self.request_interval-(time.monotonic()-self.last_request)))
        self.last_request = time.monotonic()
        payload = self.fetch(url, user_agent, **kwargs)
        saved = {'url':url, 'first_retrieved_at':utc_now().isoformat(), 'sha256':hashlib.sha256(payload).hexdigest()}
        temporary = self.directory/(key+'.tmp')
        temporary.write_bytes(payload); temporary.replace(body)
        manifest.write_text(json.dumps(saved,indent=2),encoding='utf-8')
        return payload, saved

    def _index_history(self, cik, user_agent, kwargs):
        columns = ('accessionNumber','form','filingDate','primaryDocument','items','acceptanceDateTime')
        rows, sources, offset, seen = [], [], 0, set()
        for _ in range(self.max_history_files):
            query = urlencode({'forms':'8-K','dateRange':'custom','startdt':self.low.isoformat(),
                               'enddt':self.high.isoformat(),'ciks':cik,'from':offset,'size':100})
            payload, source = self.raw('https://efts.sec.gov/LATEST/search-index?'+query, user_agent, **kwargs)
            sources.append(source); response = json.loads(payload).get('hits',{})
            total = response.get('total')
            if not isinstance(total,dict) or total.get('relation') != 'eq' or not isinstance(total.get('value'),int):
                raise ValueError('SEC search did not provide an exact result count')
            hits = response.get('hits',[])
            if not isinstance(hits,list) or (not hits and offset < total['value']):
                raise ValueError('SEC search pagination lacks required records')
            for hit in hits:
                identity = hit['_id']
                if identity in seen:
                    raise ValueError('SEC search pagination repeated a document')
                seen.add(identity); item = hit['_source']
                if cik not in {str(value).zfill(10) for value in item.get('ciks',[])}:
                    raise ValueError('SEC search returned a different issuer')
                form = item.get('file_type')
                if form not in ('8-K','8-K/A'):
                    continue
                accession, filename = identity.split(':',1)
                if accession != item.get('adsh') or not isinstance(item.get('items'),list):
                    raise ValueError('SEC search filing identity/items are incomplete')
                rows.append(dict(zip(columns,(accession,form,item['file_date'],filename,','.join(item['items']),None))))
            offset += len(hits)
            if offset >= total['value']:
                return {key:[row[key] for row in rows] for key in columns}, sources
        raise ValueError('SEC form-filtered history exceeds the declared page bound')

    def __call__(self, url, user_agent, **kwargs):
        payload, source = self.raw(url, user_agent, **kwargs)
        match = re.fullmatch(r'https://data\.sec\.gov/submissions/CIK(\d{10})\.json', url)
        if not match:
            return payload
        root = json.loads(payload)
        if str(root.get('cik','')).zfill(10) != match[1]:
            raise ValueError('historical root metadata has wrong CIK')
        columns = ('accessionNumber','form','filingDate','primaryDocument','items','acceptanceDateTime')
        required = columns[:4]
        histories = []
        for info in root.get('filings',{}).get('files',[]):
            start, end = date.fromisoformat(info['filingFrom']), date.fromisoformat(info['filingTo'])
            if end < self.low or start > self.high:
                continue
            if not re.fullmatch(r'CIK'+match[1]+r'-submissions-\d{3,6}\.json', info['name']):
                raise ValueError('unsafe historical SEC submission filename')
            histories.append(info['name'])
        blocks, sources = [root.get('filings',{}).get('recent',{})], [source]
        method = 'submissions_archives'
        if len(histories) > self.max_history_files:
            block, provenance = self._index_history(match[1], user_agent, kwargs)
            blocks.append(block); sources.extend(provenance); method = 'form_filtered_sec_search'
        else:
            for name in histories:
                raw, provenance = self.raw('https://data.sec.gov/submissions/'+name, user_agent, **kwargs)
                blocks.append(json.loads(raw)); sources.append(provenance)
        rows = {}
        for block in blocks:
            if any(not isinstance(block.get(key),list) for key in required):
                raise ValueError('historical filing columns are missing')
            count = len(block['form'])
            if any(len(block[key]) != count for key in required):
                raise ValueError('historical filing columns are misaligned')
            if any(key in block and len(block[key]) != count for key in columns):
                raise ValueError('historical optional columns are misaligned')
            for index in range(count):
                if block['form'][index] not in ('8-K','8-K/A'):
                    continue
                row = {key:block.get(key,[None]*count)[index] for key in columns}
                if row['items']:
                    row['items'] = ','.join(sorted(set(re.findall(r'\b\d\.\d{2}\b',str(row['items'])))))
                previous = rows.get(row['accessionNumber'])
                if previous:
                    if any(previous[key] != row[key] for key in required):
                        raise ValueError('conflicting duplicate accession across SEC metadata files')
                    if any(previous[key] and row[key] and previous[key] != row[key] for key in columns):
                        raise ValueError('conflicting optional metadata for a duplicate accession')
                    row = {key:previous[key] if previous[key] not in (None,'') else row[key] for key in columns}
                rows[row['accessionNumber']] = row
        root['filings']['recent'] = {key:[row[key] for row in rows.values()] for key in columns}
        root['_research_metadata_sources'] = sources
        root['_research_history_method'] = method
        root['_research_assembly_time'] = utc_now().isoformat()
        return json.dumps(root).encode()
