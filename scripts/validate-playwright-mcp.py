#!/usr/bin/env python3
"""Verify sandboxed native browser MCP against JavaScript-rendered content."""
import asyncio
import json
from pathlib import Path
import sys
import uuid

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from oracle.webui_admin import request


async def main():
    marker = 'Oracle SPA rendered ' + uuid.uuid4().hex
    fixture = root / '.oracle/webui-data/static' / ('oracle-spa-test-' + uuid.uuid4().hex + '.html')
    fixture.write_text('<!doctype html><title>Oracle SPA check</title><main id="app"></main>'
                       '<script>setTimeout(()=>{document.getElementById("app").textContent='
                       + json.dumps(marker) + '},500)</script>')
    try:
        async with streamablehttp_client('http://127.0.0.1:10131/mcp') as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                listing = await session.list_tools()
                names = {t.name for t in listing.tools}
                assert {'browser_navigate', 'browser_snapshot', 'browser_wait_for'} <= names
                for tool, arguments in [
                    ('browser_navigate', {'url': 'http://127.0.0.1:3000/static/' + fixture.name}),
                    ('browser_wait_for', {'text': marker}),
                    ('browser_snapshot', {}),
                ]:
                    result = await session.call_tool(tool, arguments)
                    text = '\n'.join(c.text for c in result.content if c.type == 'text')
                    assert not result.isError, text
                    if tool == 'browser_snapshot':
                        assert marker in text, 'JavaScript-rendered content missing from actual browser snapshot'
                external = await session.call_tool('browser_navigate', {'url': 'https://example.com/'})
                text = '\n'.join(c.text for c in external.content if c.type == 'text')
                assert not external.isError and 'Example Domain' in text, text
                await session.call_tool('browser_close', {})
        specs = request(root, '/api/v1/tools/id/server:mcp:oracle-browser/specs')['specs']
        exposed = {s['name'] for s in specs}
        assert {'browser_navigate', 'browser_snapshot', 'browser_wait_for'} <= exposed
        assert not exposed & {'browser_run_code', 'browser_evaluate', 'browser_file_upload', 'browser_fill_form', 'browser_click'}
        report = {'passed': True, 'server': '@playwright/mcp 0.0.86',
                  'playwright': '1.66.0-alpha-2026-11-18', 'chromium_revision': '1255',
                  'javascript_rendered_content_verified': True, 'public_https_navigation_verified': True,
                  'webui_exposed_tools': sorted(exposed),
                  'scope': 'Actual native MCP browser execution under the production service and WebUI discovery; model-driven chat tested separately'}
        (root / '.oracle/benchmarks/playwright-mcp.json').write_text(json.dumps(report, indent=2) + '\n')
        print(json.dumps(report))
    finally:
        fixture.unlink(missing_ok=True)


asyncio.run(main())
