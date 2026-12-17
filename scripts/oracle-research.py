#!/usr/bin/env python3
"""MiroThinker deep-research runner — universal, stdlib-only.

MiroThinker-1.7-mini is an agentic RL model: raw chat completions return its
<use_mcp_tool> scratchpad XML. This script runs the real harness loop around it:
executes each emitted tool call (google_search via SearXNG, scrape_and_extract_info
via direct fetch), feeds results back, then forces a clean prose answer from the
gathered evidence (primary Chonk synthesis as last resort). Output is always prose.

Usage:
    oracle-research.py "the question" [--rounds N] [--keep-comfy]

Kills ComfyUI first by default (CPU workload needs the RAM/GPU), matching the
run_specialist policy. Works from any copilot session/worker on this box.
"""
import argparse
import json
import re
import sys
import urllib.parse
import urllib.request

ROUTER = 'http://127.0.0.1:10110/v1'
SEARXNG = 'http://127.0.0.1:8888/search?q={q}&format=json'
BRIDGE_KILL = 'http://127.0.0.1:8091/kill'


def _chat(model, messages, timeout=1800):
    body = json.dumps({'model': model, 'messages': messages}).encode()
    req = urllib.request.Request(ROUTER + '/chat/completions', data=body,
                                 headers={'Content-Type': 'application/json'})
    for _ in range(3):
        with urllib.request.urlopen(req, timeout=timeout) as r:
            content = json.load(r)['choices'][0]['message'].get('content')
        if content:
            return content
    return ''


def _strip_html(page):
    page = re.sub(r'(?s)<(script|style)[^>]*>.*?</\1>', ' ', page)
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', page)).strip()


def _searxng(q):
    try:
        with urllib.request.urlopen(SEARXNG.format(q=urllib.parse.quote(q)), timeout=30) as r:
            data = json.load(r)
        items = [f"{it.get('title', '')}\n{it.get('url', '')}\n{(it.get('content') or '')[:500]}"
                 for it in (data.get('results') or [])[:6]]
        return '\n\n'.join(items) if items else '(no results)'
    except Exception as exc:
        return f'(search failed: {exc})'


def _execute_tool(reply):
    m = re.search(r'"q"\s*:\s*"([^"]{3,300})"', reply)
    u = re.search(r'"url"\s*:\s*"(https?://[^"]+)"', reply)
    if m and ('scrape' not in reply[:400]) and not u:
        return _searxng(m.group(1))
    if u:
        try:
            req = urllib.request.Request(u.group(1), headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=45) as r:
                return _strip_html(r.read().decode('utf-8', 'replace'))[:8000]
        except Exception as exc:
            return f'(fetch failed: {exc})'
    if m:
        return _searxng(m.group(1))
    return '(could not execute requested tool; use google_search next)'


def _prose_only(text):
    text = re.sub(r'(?s)<use_mcp_tool>.*?</use_mcp_tool>', ' ', text)
    return re.sub(r'(?s)<\w+>.*?</\w+>', ' ', text).strip()


def research(question, rounds=8):
    messages = [
        {'role': 'system', 'content': (
            'You run inside an autonomous research pipeline. When you need information, '
            'emit your tool call (google_search or scrape_and_extract_info) as usual; the '
            'harness executes it each turn and returns the content in <tool_response>. '
            'Once you have enough evidence, write the complete synthesized prose answer. '
            'Never end on an unanswered tool call.')},
        {'role': 'user', 'content': question},
    ]
    reply = ''
    for rnd in range(rounds):
        reply = _chat('mirothinker', messages)
        if '<use_mcp_tool>' not in reply:
            break
        hits = _execute_tool(reply)
        messages.append({'role': 'assistant', 'content': reply})
        tail = ('FINAL ROUND: no more tool calls allowed — write the complete prose '
                'answer now.' if rnd >= rounds - 2 else
                'Continue: search/scrape again if needed, otherwise write the final prose answer.')
        messages.append({'role': 'user', 'content':
                         f'<tool_response>\n{hits[:12000]}\n</tool_response>\n{tail}'})
    evidence = '\n\n'.join(m['content'].split('<tool_response>', 1)[-1].rsplit('</tool_response>', 1)[0]
                           for m in messages
                           if m['role'] == 'user' and '<tool_response>' in m.get('content', ''))

    def _clean(c):
        c = _prose_only(c or '')
        return c if c and '<use_mcp_tool>' not in c else ''

    if '<use_mcp_tool>' in reply:
        single = [{'role': 'user', 'content': (
            f'{question}\n\nResearch notes gathered so far:\n{evidence[-20000:]}\n\n'
            'Write the complete final answer in prose now. Plain text only. '
            'No tool calls, no XML, no scratchpad.')}]
        reply = _clean(_chat('mirothinker', single)) or _clean(reply)
    if not reply.strip():
        reply = _chat('chonk', f'{question}\n\nResearch notes gathered:\n{evidence[-20000:]}\n\n'
                               'Write the complete final answer in prose.')
    return reply.strip() or '(research produced no content)'


def main():
    ap = argparse.ArgumentParser(description='MiroThinker deep-research runner (agent loop -> prose).')
    ap.add_argument('question', help='the research question / brief')
    ap.add_argument('--rounds', type=int, default=8, help='max tool-loop rounds (default 8)')
    ap.add_argument('--keep-comfy', action='store_true', help="don't kill ComfyUI first")
    args = ap.parse_args()
    if not args.keep_comfy:
        try:
            with urllib.request.urlopen(urllib.request.Request(BRIDGE_KILL, data=b'', method='POST'),
                                        timeout=120):
                pass
        except Exception:
            pass  # bridge down or already dead: proceed anyway
    print(research(args.question, args.rounds))


if __name__ == '__main__':
    sys.exit(main())