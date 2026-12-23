#!/usr/bin/env python3
"""Read-only release verification. Never collects, publishes or updates snapshots."""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen

from analyze import build as analyze
from discover import build as discover
from source_health import build as source_health
from product_watch import build as product_watch

ROOT = Path(__file__).resolve().parents[1]
PAGES = "https://beibaolv.github.io/founderos/"
RAW = "https://raw.githubusercontent.com/beibaolv/founderos/refs/heads/main/"

def require(condition, message):
    if not condition:
        raise ValueError(message)

def instant(value):
    dt = datetime.fromisoformat(value)
    require(dt.tzinfo is not None, "timestamp lacks timezone")
    return dt

def read_snapshot(root):
    latest = (root / 'live/latest.json').read_bytes()
    data = json.loads(latest)
    current = instant(data['asOf'])
    history = []
    for p in sorted((root / 'live/history').glob('*.json')):
        raw = p.read_bytes()
        row = json.loads(raw)
        dt = instant(row['asOf'])
        require(p.name == dt.strftime('%Y%m%dT%H%M%SZ.json'), f'history timestamp mismatch: {p.name}')
        require(dt <= current, f'history newer than latest: {p.name}')
        if dt == current:
            require(raw == latest, 'latest differs from immutable current history')
        else:
            history.append(row)
    require((root / 'live/history' / current.strftime('%Y%m%dT%H%M%SZ.json')).is_file(), 'missing current immutable history')
    return data, history

def verify_input(data):
    audits = data['audits']
    observations = data['observations']
    by_source = Counter(o['source'] for o in observations)
    require(len({a['source'] for a in audits}) == len(audits), 'duplicate adapter audit')
    require(set(by_source) <= {a['source'] for a in audits}, 'observation without audit')
    require(any(a['status'] == 'ok' for a in audits), 'published total failure')
    for a in audits:
        require(a['status'] in ('ok', 'failed'), 'invalid adapter status')
        require(a['count'] == by_source[a['source']], 'adapter count mismatch: ' + a['source'])
        if a['status'] == 'failed':
            require(a['count'] == 0 and bool(a['error']), 'invalid failed adapter evidence')
    identities = [(o['source'],o['key'],o['metric'],o['unit'],o['scope']) for o in observations]
    require(len(set(identities)) == len(identities), 'duplicate observation identity')
    for o in observations:
        require(type(o['value']) is int and o['value'] >= 0, 'invalid observation value')
        require(o['url'].startswith('https://'), 'invalid observation URL')

def verify_processing(data, history, root=ROOT):
    # Exact replay uses only pre-current immutable history, not the current output itself.
    # Rebuild in collector order: source_health/discover consume the full intelligence registry.
    replay = dict(data)
    replay['intelligence'] = analyze(replay, history, root)
    replay['sourceHealth'] = source_health(replay, history, root)
    replay['discovery'] = discover(replay, history, root)
    replay['productWatch'] = product_watch(history, root, data['asOf'][:10])
    expected = {name: replay[name] for name in ('intelligence','sourceHealth','discovery','productWatch')}
    if 'sourcePolicy' in data:
        from collect import focus_sources
        focus_sources(expected)
        require(data.get('sourcePolicy') == json.loads(json.dumps(expected.pop('sourcePolicy'))), 'source selection policy differs from replay')
    for name, result in expected.items():
        require(data.get(name) == result, f'{name}: published output differs from exact replay')
    return expected

class AssetParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        path = a.get('src') if tag == 'script' else a.get('href') if tag == 'link' and a.get('rel') == 'stylesheet' else None
        if path and path.startswith('./assets/'):
            require('/' not in path[9:] and '..' not in path, 'unsafe asset path')
            self.files.append(path[2:])

def assets(index):
    parser = AssetParser()
    parser.feed(index.decode())
    require(any(p.endswith('.js') for p in parser.files) and any(p.endswith('.css') for p in parser.files), 'missing JS/CSS asset')
    return parser.files

def git_hash(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()

def fetch(url):
    with urlopen(url, timeout=20) as response:
        require(response.status == 200, f'HTTP {response.status}: {url}')
        return response.read()

def verify_deployment(root, baseline=None, get=fetch):
    index = (root / 'index.html').read_bytes()
    files = ['index.html', *assets(index), 'legacy.html', 'live/latest.json']
    require(len(set(files)) == len(files), 'duplicate deployed asset path')
    for path in files:
        expected = (root / path).read_bytes()
        require(get(PAGES + ('' if path == 'index.html' else path)) == expected, 'Pages differs: ' + path)
    require(get(RAW + 'live/latest.json') == (root / 'live/latest.json').read_bytes(), 'raw main latest differs')
    # A previous reviewed git commit is optional for ad-hoc local usage, mandatory for release sign-off.
    if baseline:
        lines = subprocess.check_output(['git','ls-tree','-r',baseline,'--','legacy.html','live/history','live/v23-baseline.json','live/intelligence.json'],cwd=root,text=True)
        require(bool(lines.strip()), 'empty baseline tree')
        for line in lines.splitlines():
            meta, path = line.split('\t',1)
            blob = meta.split()[2]
            require((root / path).is_file() and git_hash((root / path).read_bytes()) == blob, 'historical blob changed: ' + path)
    return files

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--production', action='store_true', help='compare Pages and raw-main bytes to this pinned checkout')
    parser.add_argument('--baseline', help='prior reviewed commit to check immutable history against (requires git checkout)')
    args = parser.parse_args()
    if args.baseline and not args.production:
        parser.error('--baseline requires --production')
    data, history = read_snapshot(ROOT)
    verify_input(data)
    verify_processing(data, history)
    counts = data['intelligence']['counts']
    print('PASS Input/Processing/Outcome: exact replay of published snapshot, no collection')
    print(json.dumps({'asOf':data['asOf'],'priorSnapshots':len(history),'counts':counts,
                      'domains':len(data['discovery']['domainCoverage']),
                      'gateReviews':sum(len(c['gateReview']['gates']) for c in data['intelligence']['candidates']),
                      'commercialComparisonsKnown':sum(c['growthPct'] is not None for g in data['productWatch']['commercialHistory']['byProduct'].values() for c in g['comparisons'])},ensure_ascii=False))
    if args.production:
        print('PASS Deployment: ' + ', '.join(verify_deployment(ROOT,args.baseline)))
        if not args.baseline:
            print('Historical preservation against previous git tree not checked; not release sign-off.')
    else:
        print('Deployment not checked.')
    return 0

if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f'FAIL: {exc}') from exc
