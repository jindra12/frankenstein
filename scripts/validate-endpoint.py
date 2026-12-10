#!/usr/bin/env python3
"""Live chat, tools, JSON schema, streaming and optional vision verification."""
import argparse
import base64
import json
from pathlib import Path
import re
import struct
import sys
import threading
import time
import urllib.request
import zlib

parser = argparse.ArgumentParser()
parser.add_argument('--base-url', required=True)
parser.add_argument('--model', required=True)
parser.add_argument('--key-file', type=Path)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--vision', action='store_true')
parser.add_argument('--automatic-tools', action='store_true', help='Verify model-selected tool calls without forcing a tool grammar')
parser.add_argument('--max-tokens', type=int, default=256)
parser.add_argument('--reasoning-effort', choices=['none','minimal','low','medium','high','xhigh','max'])
args = parser.parse_args()
headers = {'Content-Type': 'application/json'}
if args.key_file:
    headers['Authorization'] = 'Bearer ' + args.key_file.read_text().strip()
results = {'model': args.model, 'base_url': args.base_url, 'tests': {}, 'passed': False,
           'controls': {'reasoning_effort': args.reasoning_effort,
                        'automatic_tools': args.automatic_tools,
                        'structured_output_instruction': 'explicit JSON object'}}
stop = threading.Event()
samples = []


def monitor():
    while not stop.is_set():
        mem = next(int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines()
                   if line.startswith('MemAvailable:'))
        gpu = []
        for path in Path('/sys/class/drm').glob('card[0-9]*/device/gpu_busy_percent'):
            try:
                gpu.append(int(path.read_text().strip()))
            except OSError:
                pass
        samples.append({'memory_available_bytes': mem, 'gpu_busy_percent': gpu})
        stop.wait(0.1)


def call(name, message, **extra):
    body = {'model': args.model, 'messages': [{'role': 'user', 'content': message}],
            'temperature': 0, 'max_tokens': args.max_tokens, **extra}
    if args.reasoning_effort:
        body['reasoning_effort'] = args.reasoning_effort
    else:
        body['chat_template_kwargs'] = {'enable_thinking': False}
    request = urllib.request.Request(args.base_url.rstrip('/') + '/chat/completions',
                                     data=json.dumps(body).encode(), headers=headers)
    start = time.monotonic()
    with urllib.request.urlopen(request, timeout=600) as response:
        if body.get('stream'):
            text = ''
            finished = False
            for line in response:
                if not line.startswith(b'data: '):
                    continue
                data = line[6:].strip()
                if data == b'[DONE]':
                    finished = True
                    break
                chunk = json.loads(data)
                choices = chunk.get('choices', [])
                if choices:
                    text += choices[0].get('delta', {}).get('content') or ''
            data = {'content': text, 'done': finished}
        else:
            data = json.load(response)
    results['tests'][name] = {'seconds': time.monotonic()-start, 'response': data}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results,indent=2)+'\n')
    print(json.dumps({'test':name,'seconds':results['tests'][name]['seconds']}),flush=True)
    return data


def png_red():
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind+data)&0xffffffff)
    raw = (b'\x00' + b'\xff\x00\x00'*64)*64
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB',64,64,8,2,0,0,0))
    png += chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')
    return 'data:image/png;base64,' + base64.b64encode(png).decode()


monitor_thread = threading.Thread(target=monitor)
monitor_thread.start()
try:
    response = call('chat', 'Calculate 17 times 23. Reply with only the integer.')
    assert re.search(r'\b391\b', response['choices'][0]['message']['content']), response
    response = call('tools', 'Call add with a=17 and b=23.',
                    tools=[{'type':'function','function':{'name':'add','description':'Add two integers',
                    'parameters':{'type':'object','properties':{'a':{'type':'integer'},'b':{'type':'integer'}},
                                  'required':['a','b'],'additionalProperties':False}}}],
                    tool_choice='auto' if args.automatic_tools else {'type':'function','function':{'name':'add'}})
    assistant_call = response['choices'][0]['message']
    tool_call = assistant_call['tool_calls'][0]
    tool = tool_call['function']
    assert tool['name'] == 'add' and json.loads(tool['arguments']) == {'a':17,'b':23}, tool
    response = call('tool_roundtrip', '', messages=[
        {'role':'user','content':'Calculate 17 plus 23 using add. After the tool result, reply only with the integer sum.'},
        assistant_call,
        {'role':'tool','tool_call_id':tool_call['id'],'content':json.dumps({'result':sum(json.loads(tool['arguments']).values())})}])
    assert re.search(r'\b40\b',response['choices'][0]['message'].get('content') or ''),response
    response = call('structured', 'Calculate 17 times 23. Return ONLY a JSON object with the single key "answer" and the integer result. Do not write analysis or prose.',
                    response_format={'type':'json_schema','json_schema':{'name':'answer','strict':True,
                    'schema':{'type':'object','properties':{'answer':{'type':'integer'}},
                              'required':['answer'],'additionalProperties':False}}})
    assert json.loads(response['choices'][0]['message']['content']) == {'answer':391}, response
    response = call('streaming', 'Calculate 17 times 23. Reply with only the integer.', stream=True)
    assert response['done'] and re.search(r'\b391\b',response['content']), response
    if args.vision:
        response = call('vision', [{'type':'text','text':'What is the dominant color? Reply with one English color word.'},
                                  {'type':'image_url','image_url':{'url':png_red()}}])
        assert 'red' in response['choices'][0]['message']['content'].lower(), response
    results['passed'] = True
except Exception as error:
    results['error'] = str(error)
finally:
    stop.set()
    monitor_thread.join()
    results['minimum_available_memory_bytes'] = min(s['memory_available_bytes'] for s in samples)
    results['maximum_gpu_busy_percent'] = max((x for s in samples for x in s['gpu_busy_percent']), default=None)
    if results['minimum_available_memory_bytes'] < 20_000_000_000:
        results['passed'] = False
        results['resource_failure'] = '20GB RAM headroom violated'
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps({key: value for key, value in results.items() if key != 'tests'},indent=2))
sys.exit(0 if results['passed'] else 1)
