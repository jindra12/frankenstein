#!/usr/bin/env python3
"""Exercise the maintained MCP server through the official Python MCP client."""
import asyncio
import json
from pathlib import Path
import secrets
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

root=Path(__file__).resolve().parents[1]
async def main():
    workspace=root/'.oracle/mcp-workspace';workspace.mkdir(exist_ok=True)
    marker=secrets.token_hex(12);canary=workspace/'verification.txt';canary.write_text(marker+'\n')
    parameters=StdioServerParameters(command=str(root/'.oracle/runtimes/node/node-v24.24.0-linux-x64/bin/node'),args=[str(root/'.oracle/runtimes/mcp-filesystem/node_modules/@modelcontextprotocol/server-filesystem/dist/index.js'),str(workspace)])
    async with stdio_client(parameters) as (read,write):
        async with ClientSession(read,write) as session:
            initialized=await session.initialize();listing=await session.list_tools();names=[t.name for t in listing.tools]
            assert 'read_text_file' in names and 'list_directory' in names,names
            result=await session.call_tool('read_text_file',{'path':str(canary)})
            assert not result.is_error and any(marker in c.text for c in result.content if c.type=='text'),result
            denied=await session.call_tool('read_text_file',{'path':'/etc/hostname'})
            assert denied.is_error,'Server accepted a path outside its approved root'
            report={'passed':True,'server':'@modelcontextprotocol/server-filesystem@2.4.2','node':'24.24.0','tools_discovered':names,'actual_read_verified':True,'out_of_scope_path_denied':True,'scope':'Native MCP transport and server boundary; Hermes tool execution is a separate check'}
            (root/'.oracle/benchmarks/filesystem-mcp.json').write_text(json.dumps(report,indent=2)+'\n')
            print(json.dumps(report))
asyncio.run(main())
