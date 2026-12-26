"""Offline cross-host comparison for the five optional Form 4 jobs."""
from hashlib import sha256
import json
from pathlib import Path

from finance_ai.form4_daily import history
from finance_ai.form4_forward import DIRECTORY, PIN, digest, latest
from finance_ai.form4_intake import ROOT as INTAKE, coverage, report
from finance_ai.form4_liquidity import OUT, read
from finance_ai.form4_screen import ROOT as SCREEN, load
from finance_ai.form4_daily import ROOT as DAILY


def fingerprint(root):
    mapping = root/'data/ownership_tickers.json'
    if not json.loads(mapping.read_bytes()):
        raise ValueError('Empty ticker mapping')
    files = [mapping]
    for folder in (INTAKE, SCREEN, DAILY, DIRECTORY, OUT):
        entries = list((root/folder).rglob('*'))
        if any(p.is_symlink() or p.suffix == '.tmp' for p in entries):
            raise ValueError('Unexpected link or temporary file')
        files.extend(p for p in entries if p.is_file())
    if digest(load(root/DIRECTORY/'registration.json')) != PIN or not latest(root):
        raise ValueError('Missing or invalid forward registration or report')
    read(root, 'prior.json')
    if not coverage(root) or not history(root) or not (root/SCREEN/'latest.json').is_file():
        raise ValueError('Missing screen, intake coverage or daily archive')
    report(root)
    for path in (root/SCREEN).rglob('*.json'):
        load(path)
    hashes = {p.relative_to(root).as_posix(): sha256(p.read_bytes()).hexdigest() for p in files}
    return len(files), digest(hashes)


if __name__ == '__main__':
    print(*fingerprint(Path.cwd()))
