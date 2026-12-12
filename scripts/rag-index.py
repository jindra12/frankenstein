#!/usr/bin/env python3
"""Incremental local RAG indexing: embed markdown/text files into Qdrant.

Long documents are split into paragraph-aware chunks so every embedding fits
within the oracle-embedding model's physical batch-size limit (2048 tokens).
Point IDs are deterministic UUIDs derived from file path and chunk position,
so re-indexing updates existing points instead of accumulating duplicates —
Python's built-in hash() is process-salted and previously caused stale copies
to pile up in the collection.

When a document changes, its previously indexed points are removed first (via
a source filter), so chunk-count changes never leave orphaned vectors behind.
Indexing remains incremental: only files whose modification time changed since
the last run are re-processed.
"""
import json, sys, urllib.request, urllib.error, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QDRANT = 'http://127.0.0.1:6333'
EMB = 'http://127.0.0.1:10103/v1/embeddings'
COLLECTION = 'oracle-docs'
MAX_CHUNK_CHARS = 5000     # stays within the model's 2048-token batch limit
CHUNK_OVERLAP_CHARS = 400  # light overlap so context is not severed at boundaries


def api(method, path, data=None):
    req = urllib.request.Request(QDRANT + path, data=json.dumps(data).encode() if data else None,
                                 headers={'Content-Type': 'application/json'}, method=method)
    return json.load(urllib.request.urlopen(req, timeout=60))


def embed(text):
    """Embed a single chunk, halving input on server-side size errors."""
    attempt = text
    while len(attempt) >= 100:
        try:
            req = urllib.request.Request(EMB, data=json.dumps({'model': 'oracle-embedding', 'input': attempt}).encode(),
                                         headers={'Content-Type': 'application/json'})
            return json.load(urllib.request.urlopen(req, timeout=120))['data'][0]['embedding']
        except urllib.error.HTTPError as e:
            if e.code == 500:
                attempt = attempt[:len(attempt) // 2]
                continue
            raise
    raise RuntimeError('text chunk too small to embed reliably')


def point_id(source, index):
    """Stable UUID for a document chunk — deterministic across processes."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f'{source}#chunk-{index}'))


def chunk_text(text):
    """Split text into paragraph-aware chunks within MAX_CHUNK_CHARS, with light overlap."""
    chunks = []
    current = ''
    for para in text.split('\n\n'):
        para = para.strip()
        if not para:
            continue
        candidate = f'{current}\n\n{para}' if current else para
        if len(candidate) <= MAX_CHUNK_CHARS:
            current = candidate
            continue
        if current:
            chunks.append(current)
            current = ''
        while len(para) > MAX_CHUNK_CHARS:
            chunks.append(para[:MAX_CHUNK_CHARS])
            para = para[MAX_CHUNK_CHARS - CHUNK_OVERLAP_CHARS:]
        current = para
    if current:
        chunks.append(current)
    return chunks or ([text.strip()] if text.strip() else [])


def index_file(path, relative):
    """(Re)index one document: clear its stale points, then upsert fresh chunks."""
    api('POST', f'/collections/{COLLECTION}/points/delete',
        {'filter': {'must': [{'key': 'source', 'match': {'value': relative}}]}})
    chunks = chunk_text(path.read_text())
    points = []
    total = len(chunks)
    for i, chunk in enumerate(chunks):
        points.append({
            'id': point_id(relative, i),
            'vector': embed(chunk),
            'payload': {'source': relative, 'chunk': i, 'chunks_total': total},
        })
    if points:
        api('PUT', f'/collections/{COLLECTION}/points', {'points': points})
    return total


def main():
    files = sorted(p for p in (ROOT / 'docs').glob('*.md'))
    state_path = ROOT / '.oracle/state/rag-index.json'
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    cols = api('GET', '/collections')['result']['collections']
    if COLLECTION not in [c['name'] for c in cols]:
        api('PUT', f'/collections/{COLLECTION}', {'vectors': {'size': 1024, 'distance': 'Cosine'}})
    count = 0
    for p in files:
        relative = str(p.relative_to(ROOT))
        mtime = p.stat().st_mtime
        if state.get(relative) == mtime:
            continue
        n_chunks = index_file(p, relative)
        state[relative] = mtime
        count += 1
        print(f'  indexed {relative} ({n_chunks} chunk{"s" if n_chunks != 1 else ""})')
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state))
    print(f'indexed {count} changed file{"s" if count != 1 else ""}')


if __name__ == '__main__':
    main()