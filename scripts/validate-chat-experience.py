#!/usr/bin/env python3
"""Synthetic conversational regression checks with real streamed latency."""
import argparse
import collections
import json
from pathlib import Path
import re
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--model',required=True);p.add_argument('--long-context',action='store_true');args=p.parse_args()
key=(ROOT/'.oracle/secrets/oracle-api-key').read_text().strip()
checks=[('greeting',[{'role':'user','content':'Hello! Reply with exactly: Hello, how can I help?'}],lambda s:s.strip()=='Hello, how can I help?'),
        ('negation',[{'role':'user','content':'Do not translate this instruction. Reply with only the English word Ready.'}],lambda s:s.strip().rstrip('.')=='Ready'),
        ('history',[{'role':'user','content':'My test project is named Maple. Remember that name.'},{'role':'assistant','content':'Your project is named Maple.'},{'role':'user','content':'What is my project named? Reply with only the name.'}],lambda s:s.strip().rstrip('.')=='Maple'),
        ('short_explanation',[{'role':'user','content':'In three short sentences, explain how to safely save a text file before closing an editor. Do not repeat yourself.'}],lambda s:len(s.strip())>40)]
if args.long_context:
    checks.append(('long_context',[{'role':'user','content':'The verification code is maple-73.\n'+('Ordinary filler text for a context capacity test.\n'*1800)+'\nWhat was the verification code? Reply with only the code.'}],lambda s:s.strip().rstrip('.')=='maple-73'))
result={'model':args.model,'tests':[],'passed':True,'scope':'Synthetic chat regressions, not comprehensive language-quality certification'}
for name,messages,check in checks:
    body={'model':args.model,'messages':messages,'temperature':0,'max_tokens':512,'stream':True,'stream_options':{'include_usage':True}}
    start=time.monotonic();first=None;content='';usage=None;finish=None
    request=urllib.request.Request('http://127.0.0.1:10110/v1/chat/completions',data=json.dumps(body).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+key})
    try:
        with urllib.request.urlopen(request,timeout=600) as response:
            for line in response:
                if not line.startswith(b'data: '):continue
                raw=line[6:].strip()
                if raw==b'[DONE]':break
                data=json.loads(raw);usage=data.get('usage') or usage
                for choice in data.get('choices',[]):
                    text=choice.get('delta',{}).get('content') or ''
                    if text and first is None:first=time.monotonic()-start
                    content+=text;finish=choice.get('finish_reason') or finish
        words=re.findall(r'\w+',content.lower());ngrams=[tuple(words[i:i+5]) for i in range(max(0,len(words)-4))]
        repeats=0 if not ngrams else 1-len(set(ngrams))/len(ngrams)
        passed=check(content) and repeats<0.25 and finish!='length'
        item={'name':name,'passed':passed,'seconds':time.monotonic()-start,'first_content_seconds':first,'content':content,'repeated_5gram_fraction':repeats,'finish_reason':finish,'usage':usage}
        if name=='long_context' and (not usage or usage.get('prompt_tokens',0)<=7509):item['passed']=False;item['error']='Did not prove a prompt longer than the reported WebUI failure'
    except Exception as error:item={'name':name,'passed':False,'error':str(error),'seconds':time.monotonic()-start}
    result['tests'].append(item);result['passed'] &= item['passed']
    path=ROOT/f'.oracle/benchmarks/{args.model}-chat-experience.json';path.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(item),flush=True)
raise SystemExit(0 if result['passed'] else 1)
