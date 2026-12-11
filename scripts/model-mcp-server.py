#!/usr/bin/env python3
"""Oracle model-management MCP server: discover, load/unload, resources, inference."""
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROUTER = 'http://127.0.0.1:10110'


def get(path):
    with urllib.request.urlopen(ROUTER + path, timeout=30) as r:
        return json.load(r)


def tools():
    from mcp.server import Server
    from mcp.types import Tool, TextContent
    server = Server('oracle-models')

    @server.list_tools()
    async def list_tools():
        return [
            Tool(name='list_models', description='List registered models and states.', inputSchema={'type': 'object'}),
            Tool(name='resources', description='RAM, disk and GPU availability.', inputSchema={'type': 'object'}),
            Tool(name='inference', description='Run a chat completion through the router.',
                 inputSchema={'type': 'object', 'properties': {'model': {'type': 'string'}, 'prompt': {'type': 'string'}}, 'required': ['model', 'prompt']}),
            Tool(name='specialist', description='Run translate, research, tts, music or video via chat-compatible scripts.',
                 inputSchema={'type': 'object', 'properties': {'task': {'type': 'string'}, 'input': {'type': 'string'}}, 'required': ['task', 'input']}),
            Tool(name='songe', description='Trigger Songe learning: sleep (train now), status, undo; optional model qwen4/inkling/flash-next.',
                 inputSchema={'type': 'object', 'properties': {'command': {'type': 'string'}, 'model': {'type': 'string'}}, 'required': ['command']}),
        ]

    @server.call_tool()
    async def call(name, args):
        if name == 'list_models':
            models = get('/v1/models')['data']
            return [TextContent(type='text', text=json.dumps([m['id'] for m in models]))]
        if name == 'resources':
            mem = {l.split()[0].rstrip(':'): l.split()[1] for l in Path('/proc/meminfo').read_text().splitlines()}
            disk = urllib.request.urlopen  # placeholder removed below
            import shutil
            total, used, free = shutil.disk_usage('/')
            return [TextContent(type='text', text=json.dumps({'mem_total_kb': mem['MemTotal'], 'mem_available_kb': mem['MemAvailable'], 'disk_free_gb': round(free / 2**30)}))]
        if name == 'inference':
            req = urllib.request.Request(ROUTER + '/v1/chat/completions',
                data=json.dumps({'model': args['model'], 'messages': [{'role': 'user', 'content': args['prompt']}], 'max_tokens': 256}).encode(),
                headers={'Content-Type': 'application/json'})
            r = json.load(urllib.request.urlopen(req, timeout=300))
            return [TextContent(type='text', text=r['choices'][0]['message']['content'] or '')]
        if name == 'specialist':
            import subprocess
            r = subprocess.run([str(ROOT/'scripts/specialist-chat.sh'), args['task'], args['input']],
                               capture_output=True, text=True, timeout=2400)
            return [TextContent(type='text', text=r.stdout or r.stderr)]
        if name == 'songe':
            import subprocess, re as _re
            cfg = Path.home()/'.local/share/songe/config.toml'
            paths={'qwen4':ROOT/'.oracle/models'/json.loads((ROOT/'config/qwen4.lock.json').read_text())['id'],
                   'inkling':ROOT/'.oracle/models/inkling-v3-1',
                   'flash-next':ROOT/'.oracle/models/flash-next-gsq-rco-iq3-s'}
            if args.get('model') in paths:
                gguf=(paths['qwen4']/next(a['filename'] for a in json.loads((ROOT/'config/qwen4.lock.json').read_text())['artifacts'] if a['role']=='weights')) if args['model']=='qwen4' else next(paths[args['model']].glob('*.gguf'))
                cfg.write_text(_re.sub(r'^model = ".*"',f'model = "{gguf}"',cfg.read_text(),flags=_re.M))
            r = subprocess.run([str(Path.home()/'.local/bin/songe'), args['command']], capture_output=True, text=True, timeout=60)
            return [TextContent(type='text', text=r.stdout or r.stderr)]
        raise ValueError(name)

    return server


if __name__ == '__main__':
    import asyncio
    from mcp.server.stdio import stdio_server
    async def main():
        async with stdio_server() as (r, w):
            server = tools()
            await server.run(r, w, initialization_options=server.create_initialization_options())
    asyncio.run(main())
