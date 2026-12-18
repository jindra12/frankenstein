#!/usr/bin/env python3
"""Oracle Docs RAG — MCP server exposing the local Qdrant knowledge base.

Gives every Copilot session (any model routed through the oracle provider)
one tool, `oracle_rag_search`, backed by the `oracle-docs` Qdrant collection
built by scripts/rag-index.py. Queries are embedded with the resident
oracle-embedding model through llama-swap; retrieval is plain cosine search.

Stdlib only, newline-delimited JSON-RPC over stdio. Register with:
    copilot mcp add oracle-rag -- python3 /home/jan/frankenstein/scripts/oracle-rag-mcp.py
"""
import importlib.util
import json
import sys
import urllib.request
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QDRANT = 'http://127.0.0.1:6333'
COLLECTION = 'oracle-docs'
EMBED_URL = 'http://127.0.0.1:10110/v1/embeddings'  # llama-swap router (proxies to run-embeddings.sh)
EMBED_MODEL = 'oracle-embedding'
PROTOCOL_VERSIONS = ('2025-06-18', '2025-03-26', '2024-11-05')

# Reuse rag-index's chunker so returned snippets match indexed chunks exactly.
_spec = importlib.util.spec_from_file_location('rag_index', ROOT / 'scripts' / 'rag-index.py')
_rag = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_rag)


def post(url, payload, timeout=120):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={'Content-Type': 'application/json'}, method='POST')
    return json.load(urllib.request.urlopen(req, timeout=timeout))


def embed(text):
    """Embed one query chunk, halving input on server-side size errors."""
    attempt = text
    while len(attempt) >= 10:
        try:
            data = post(EMBED_URL, {'model': EMBED_MODEL, 'input': attempt})
            return data['data'][0]['embedding']
        except urllib.error.HTTPError as e:
            if e.code == 500:
                attempt = attempt[:len(attempt) // 2]
                continue
            raise
    raise RuntimeError('query too small to embed reliably')


def search(query, limit):
    vector = embed(query)
    result = post(f'{QDRANT}/collections/{COLLECTION}/points/search',
                  {'vector': vector, 'limit': limit, 'with_payload': True}, timeout=30)
    out = []
    for point in result['result']:
        payload = point.get('payload') or {}
        out.append((point.get('score', 0.0), payload.get('source', '?'),
                    payload.get('chunk'), payload.get('chunks_total')))
    return out


def chunk_snippet(source, index, max_chars=1200):
    """Re-derive the indexed chunk text from the current file on disk."""
    path = ROOT / source
    try:
        chunks = _rag.chunk_text(path.read_text(encoding='utf-8', errors='replace'))
        return chunks[int(index)] if 0 <= int(index) < len(chunks) else ''
    except (OSError, ValueError, IndexError):
        return ''


def handle_call(name, arguments):
    if name != 'oracle_rag_search':
        raise ValueError(f'unknown tool: {name}')
    query = (arguments or {}).get('query', '').strip()
    if not query:
        raise ValueError('query must not be empty')
    limit = min(max(int((arguments or {}).get('limit', 6)), 1), 20)
    hits = search(query, limit)
    if not hits:
        return 'No matches in oracle-docs.'
    lines = [f'Matches from the Oracle Docs knowledge base (Qdrant `{COLLECTION}`):\n']
    for score, source, payload_index, total in hits:
        snippet = chunk_snippet(source, payload_index) if payload_index is not None else ''
        if not snippet:
            snippet = '(file changed since indexing — read the doc directly)'
        elif len(snippet) > 1200:
            snippet = snippet[:1200] + '…'
        lines.append(f'### {source} chunk {payload_index}/{total} (score {score:.3f})\n{snippet}\n')
    lines.append('Read the referenced doc files under docs/ directly for full context.')
    return '\n'.join(lines)


def main():
    if '--http' in sys.argv:
        return http_main()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        result = dispatch(msg)
        if result is None:  # notification
            continue
        sys.stdout.write(json.dumps({'jsonrpc': '2.0', 'id': msg.get('id'), 'result': result}) + '\n')
        sys.stdout.flush()


def dispatch(msg):
    """Handle one JSON-RPC message; returns None for notifications."""
    method = msg.get('method')
    msg_id = msg.get('id')
    if msg_id is None:
        return None
    if method == 'initialize':
        return {
            'protocolVersion': PROTOCOL_VERSIONS[0],
            'capabilities': {'tools': {}},
            'serverInfo': {'name': 'oracle-rag', 'version': '1.1.0'},
        }
    if method == 'tools/list':
        return {'tools': [{
            'name': 'oracle_rag_search',
            'description': ('Semantic search over the Oracle of Prague installation knowledge base '
                            '(docs/: installation state, model documentation, checkpoints, decisions). '
                            'Use before planning, deciding, or answering questions about this box; '
                            'it reduces hallucination by grounding answers in indexed facts.'),
            'inputSchema': {
                'type': 'object',
                'properties': {
                    'query': {'type': 'string', 'description': 'Natural-language question or topic.'},
                    'limit': {'type': 'integer', 'description': 'Max chunks (1-20, default 6).'},
                },
                'required': ['query'],
            },
        }]}
    if method == 'tools/call':
        params = msg.get('params') or {}
        try:
            text = handle_call(params.get('name'), params.get('arguments'))
            return {'content': [{'type': 'text', 'text': text}]}
        except Exception as e:  # surface failures to the model, keep the server alive
            return {'content': [{'type': 'text', 'text': f'oracle_rag_search failed: {e}'}],
                    'isError': True}
    if method == 'ping':
        return {}
    return {'error': f'method not found: {method}'}


def http_main():
    """Stateless Streamable HTTP MCP endpoint for remote tailnet clients."""
    import http.server
    port_arg = sys.argv[sys.argv.index('--http') + 1:]
    port = int(port_arg[0]) if port_arg else 8451

    class Handler(http.server.BaseHTTPRequestHandler):
        def _send(self, code, body, ctype='application/json'):
            raw = body.encode() if isinstance(body, str) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self):
            if self.path.rstrip('/') not in ('/mcp', ''):
                return self._send(404, {'error': 'not found'})
            length = int(self.headers.get('Content-Length', 0))
            try:
                msg = json.loads(self.rfile.read(length) or b'{}')
            except json.JSONDecodeError:
                return self._send(400, {'error': 'bad json'})
            result = dispatch(msg)
            if result is None:
                return self._send(202, '')
            return self._send(200, {'jsonrpc': '2.0', 'id': msg.get('id'), 'result': result})

        def do_GET(self):
            if self.path in ('/health', '/'):
                return self._send(200, {'status': 'ok', 'collection': COLLECTION})
            return self._send(405, {'error': 'method not allowed'})

        def do_DELETE(self):
            return self._send(204, '')

        def log_message(self, fmt, *args):
            pass  # silence per-request logging

    http.server.ThreadingHTTPServer(('127.0.0.1', port), Handler).serve_forever()


if __name__ == '__main__':
    main()