#!/usr/bin/env python3
"""Verify native Nanbeige conversation/tool behavior and record grammar limits."""
import json
from pathlib import Path
import time
import urllib.error
import urllib.request
root=Path(__file__).resolve().parents[1]
url='http://127.0.0.1:10104/v1/chat/completions'
report={'model':'nanbeige','processor':'cpu','context_slot':262144,'tests':{},'limitations':[],'passed':False}
minimum=2**63

def call(messages,**extra):
    global minimum
    available=next(int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:'));minimum=min(minimum,available);assert available>=20_000_000_000
    data={'model':'nanbeige','messages':messages,'temperature':0,'max_tokens':768,**extra}
    request=urllib.request.Request(url,data=json.dumps(data).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(request,timeout=180) as response:
        if data.get('stream'):
            text='';done=False
            for line in response:
                if not line.startswith(b'data: '):continue
                payload=line[6:].strip()
                if payload==b'[DONE]':done=True;break
                x=json.loads(payload)
                if x.get('choices'):text+=x['choices'][0].get('delta',{}).get('content') or ''
            return {'content':text,'done':done}
        return json.load(response)

start=time.monotonic()
try:
    prompt=[{'role':'user','content':'Calculate 17 times 23. Reply with only the integer.'}]
    result=call(prompt);assert result['choices'][0]['message']['content'].strip()=='391',result
    report['tests']['chat']={'passed':True,'native_timings':result.get('timings')}
    tools=[{'type':'function','function':{'name':'add','description':'Add two integers','parameters':{'type':'object','properties':{'a':{'type':'integer'},'b':{'type':'integer'}},'required':['a','b'],'additionalProperties':False}}}]
    messages=[{'role':'user','content':'Call add with a=17 and b=23. Do not solve it yourself.'}]
    result=call(messages,tools=tools,tool_choice='auto');assistant=result['choices'][0]['message'];tool=assistant['tool_calls'][0];assert tool['function']['name']=='add' and json.loads(tool['function']['arguments'])=={'a':17,'b':23},tool
    result=call(messages+[assistant,{'role':'tool','tool_call_id':tool['id'],'content':'40'}],tools=tools,tool_choice='auto');assert '40' in result['choices'][0]['message']['content'],result
    report['tests']['automatic_tool_roundtrip']={'passed':True,'tool':'add','verified_result':40}
    result=call(prompt,stream=True);assert result['done'] and result['content'].strip()=='391',result
    report['tests']['streaming']={'passed':True}
    schema={'type':'json_schema','json_schema':{'name':'answer','strict':True,'schema':{'type':'object','properties':{'answer':{'type':'integer'}},'required':['answer'],'additionalProperties':False}}}
    try:
        result=call([{'role':'user','content':'Calculate 17 times 23 and return it in the answer field.'}],response_format=schema)
        assert json.loads(result['choices'][0]['message']['content'])=={'answer':391}
        report['tests']['strict_json']={'passed':True}
    except urllib.error.HTTPError as error:
        body=error.read().decode();assert error.code==400 and 'sampler' in body.lower(),body
        report['limitations'].append('Pinned llama.cpp generic template grammar fails to initialize for strict JSON and forced function calls; automatic tool calls work. Zero reasoning budget has the same grammar failure.')
    report['passed']=True
except Exception as error:report['error']=str(error)
finally:
    report['minimum_available_memory_bytes_at_requests']=minimum;report['seconds']=time.monotonic()-start
    (root/'.oracle/benchmarks/nanbeige-native.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
raise SystemExit(0 if report['passed'] else 1)
