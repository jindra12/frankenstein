#!/usr/bin/env python3
"""Exercise the actual configured stdio MCP handshake and read-only tools."""
import argparse
import asyncio
import datetime
import json
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
report = {'passed': False, 'server': 'oracle-models', 'transport': 'stdio',
          'checked_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'steps': [], 'scope': 'Actual MCP initialization, tool discovery and read-only resource/model-list calls. No inference, unload or training.'}

def errors(error):
    if isinstance(error, BaseExceptionGroup):
        return [item for child in error.exceptions for item in errors(child)]
    return [f'{type(error).__name__}: {error}']

async def main():
    params = StdioServerParameters(command=str(root/'scripts/run-model-mcp.sh'), cwd=str(root))
    with (root/'.oracle/model-mcp-validation.stderr').open('w') as errlog:
        async with asyncio.timeout(30):
            async with stdio_client(params, errlog=errlog) as (read, write):
                async with ClientSession(read, write) as session:
                    initialized = await session.initialize()
                    assert initialized.serverInfo.name == 'oracle-models'
                    assert initialized.capabilities.tools is not None, 'Server did not advertise tools'
                    report['steps'].append('initialize')
                    discovered = await session.list_tools()
                    names = {tool.name for tool in discovered.tools}
                    assert {'resources', 'list_models', 'inference'} <= names
                    report['tools'] = sorted(names)
                    report['steps'].append('tools/list')
                    for name in ['resources', 'list_models']:
                        result = await session.call_tool(name, {})
                        assert not result.isError, result
                        data = json.loads('\n'.join(part.text for part in result.content if part.type == 'text'))
                        if name == 'resources':
                            assert int(data['mem_available_kb']) > 0 and data['disk_free_gb'] > 0
                            report['resources'] = data
                        else:
                            assert isinstance(data, list) and 'qwen4' in data and 'inkling' in data
                            report['models'] = data
                        report['steps'].append(f'tools/call:{name}')
    report['passed'] = True

try:
    asyncio.run(main())
except Exception as error:
    report['errors'] = errors(error)
finally:
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))
raise SystemExit(0 if report['passed'] else 1)
