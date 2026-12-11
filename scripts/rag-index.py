#!/usr/bin/env python3
"""Incremental local RAG indexing: embed markdown/text files into Qdrant."""
import json, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QDRANT = 'http://127.0.0.1:6333'
EMB = 'http://127.0.0.1:10103/v1/embeddings'
COLLECTION = 'oracle-docs'


def api(method, path, data=None):
    req = urllib.request.Request(QDRANT + path, data=json.dumps(data).encode() if data else None,
                                 headers={'Content-Type': 'application/json'}, method=method)
    return json.load(urllib.request.urlopen(req, timeout=60))


def embed(text):
    req = urllib.request.Request(EMB, data=json.dumps({'model': 'oracle-embedding', 'input': text}).encode(),
                                 headers={'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(req, timeout=120))['data'][0]['embedding']


def main():
    files = sorted(p for p in (ROOT / 'docs').glob('*.md'))
    state_path = ROOT / '.oracle/state/rag-index.json'
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    cols = api('GET', '/collections')['result']['collections']
    if COLLECTION not in [c['name'] for c in cols]:
        api('PUT', f'/collections/{COLLECTION}', {'vectors': {'size': 1024, 'distance': 'Cosine'}})
    count = 0
    for p in files:
        mtime = p.stat().st_mtime
        if state.get(str(p)) == mtime:
            continue
        text = p.read_text()[:8000]
        points = [{'id': hash(str(p)) % (2**63), 'vector': embed(text), 'payload': {'source': str(p)}}]
        api('PUT', f'/collections/{COLLECTION}/points', {'points': points})
        state[str(p)] = mtime
        count += 1
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state))
    print(f'indexed {count} changed files')


if __name__ == '__main__':
    main()