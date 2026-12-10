#!/usr/bin/env python3
"""Verify official Git MCP transport, repository confinement and WebUI filtering."""
import asyncio
import json
from pathlib import Path
import sys

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from oracle.webui_admin import request


async def main():
    verified = []
    unsupported = []
    async with streamablehttp_client('http://127.0.0.1:10130/mcp') as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            for name, extra, expected in [
                ('git_status', {}, 'Repository status:'),
                ('git_log', {'max_count': 2}, 'commit'),
                ('git_diff_unstaged', {}, 'Unstaged changes:'),
                ('git_diff_staged', {}, 'Staged changes:'),
                ('git_show', {'revision': 'HEAD:AGENTS.md'}, 'Oracle of Prague'),
            ]:
                result = await session.call_tool(name, {'repo_path': str(root), **extra})
                text = '\n'.join(c.text for c in result.content if c.type == 'text')
                if result.isError or expected.lower() not in text.lower():
                    unsupported.append({'tool': name, 'error': text[:500]})
                else:
                    verified.append(name)
            denied = await session.call_tool('git_status', {'repo_path': '/tmp'})
            assert denied.isError, 'Git server accepted another repository'
    specs = request(root, '/api/v1/tools/id/server:mcp:oracle-git/specs')['specs']
    exposed = {s['name'] for s in specs}
    assert set(verified) <= exposed
    assert not exposed & {'git_add', 'git_commit', 'git_reset', 'git_checkout', 'git_merge', 'git_create_branch'}
    assert not exposed & {item['tool'] for item in unsupported}, 'Unsupported operations must not be exposed'
    report = {'passed': True, 'server': 'mcp-server-git 2026.12.5',
              'actual_tools_executed': verified, 'unsupported': unsupported, 'repository_object_format': 'sha256',
              'out_of_scope_path_denied': True, 'webui_exposed_tools': sorted(exposed),
              'scope': 'Actual native MCP calls and WebUI discovery/filtering; model-driven WebUI chat checked separately'}
    (root / '.oracle/benchmarks/git-mcp.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))


asyncio.run(main())
