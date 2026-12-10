#!/usr/bin/env python3
"""Exercise the deployed NPU model with synthetic conversations and sampling A/B.

This is an installation benchmark, not an inference service. Responses are kept
in the ignored benchmark directory for review; structural checks cannot certify
general language quality.
"""
import argparse
import json
from pathlib import Path
import re
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--model', choices=['gpt-oss','gpt-oss-reference'], default='gpt-oss')
p.add_argument('--profiles', nargs='+', choices=['runtime', 'unrestricted','conservative'], default=['runtime', 'unrestricted'])
args = p.parse_args()
key = (ROOT / '.oracle/secrets/oracle-api-key').read_text().strip()
cases = [
    ('greeting', [{'role': 'user', 'content': 'Hey there! How are you? Please answer briefly.'}],
     lambda s: 8 <= len(s) <= 900),
    ('meaning', [{'role': 'user', 'content': 'I said "break a leg" before my friend went on stage. Did I want my friend to get injured? Explain in two sentences.'}],
     lambda s: any(x in s.lower() for x in ['good luck', 'well', 'success']) and any(x in s.lower() for x in ['no', 'not', 'rather'])),
    ('history', [{'role': 'user', 'content': 'My project is called Maple, and my cat is called Hazel.'},
                 {'role': 'assistant', 'content': 'Your project is Maple and your cat is Hazel.'},
                 {'role': 'user', 'content': 'Which is my project? Answer with only its name.'}],
     lambda s: s.strip().rstrip('.') == 'Maple'),
    ('correction', [{'role': 'user', 'content': 'We meet on Tuesday.'},
                    {'role': 'assistant', 'content': 'Tuesday, understood.'},
                    {'role': 'user', 'content': 'Correction: Thursday, not Tuesday. Which day do we meet? Answer with only the day.'}],
     lambda s: s.strip().rstrip('.') == 'Thursday'),
    ('arithmetic', [{'role': 'user', 'content': 'I have 12 apples, give away 5, and buy 3 more. How many apples do I have? Answer with only the number.'}],
     lambda s: s.strip().rstrip('.') == '10'),
    ('comprehension', [{'role': 'user', 'content': 'Mira lent the blue book to Tomas. Eva kept the red book. Who has the blue book? Answer with only the name.'}],
     lambda s: s.strip().rstrip('.') == 'Tomas'),
    ('czech', [{'role': 'user', 'content': 'Odpověz česky dvěma krátkými větami: Jaký je rozdíl mezi pamětí RAM a diskem SSD?'}],
     lambda s: 'ram' in s.lower() and 'ssd' in s.lower() and len(s) >= 60),
    ('coherence', [{'role': 'user', 'content': 'Write one clear paragraph of 70 to 110 words explaining why restarting an editor does not recover an unsaved file reliably. Give one practical way to prevent losing work. Do not repeat sentences.'}],
     lambda s: 55 <= len(s.split()) <= 150 and any(x in s.lower() for x in ['save', 'saving', 'autosave'])),
]
report = {'model': args.model, 'context': 32768, 'tests': [],
          'scope': 'Synthetic NPU conversation and sampling regression; semantic review remains necessary'}
target = ROOT / f'.oracle/benchmarks/{args.model}-quality.json'
target.parent.mkdir(parents=True, exist_ok=True)
for profile in args.profiles:
    for name, messages, check in cases:
        # runtime: the pinned FLM GPT-OSS defaults. unrestricted: isolate its
        # narrow top-k/min-p and repetition penalty from the checkpoint itself.
        sampling = {} if profile == 'runtime' else {
            'temperature': 1.0, 'top_p': 1.0, 'top_k': 0, 'min_p': 0.0,
            'repetition_penalty': 1.0, 'presence_penalty': 0.0, 'frequency_penalty': 0.0}
        if profile=='conservative':sampling={'temperature':0.2,'top_k':40,'top_p':0.9,'min_p':0.05,'repetition_penalty':1.1,'seed':42}
        body = {'model': args.model, 'messages': messages, 'max_tokens': 1024,
                'reasoning_effort': 'low', 'stream': False, **sampling}
        start = time.monotonic()
        item = {'profile': profile, 'case': name, 'sampling': sampling}
        try:
            req = urllib.request.Request('http://127.0.0.1:10110/v1/chat/completions',
                data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', 'Authorization': 'Bearer '+key})
            with urllib.request.urlopen(req, timeout=600) as response:
                data = json.load(response)
            choice = data['choices'][0]
            content = choice['message'].get('content') or ''
            words = re.findall(r'\w+', content.lower())
            grams = [tuple(words[i:i+5]) for i in range(max(0, len(words)-4))]
            repeated = 1-len(set(grams))/len(grams) if grams else 0
            leaked = any(t in content for t in ['<|channel|>', '<|message|>', '<|im_start|>', '<|return|>'])
            item.update(content=content, passed=bool(check(content) and repeated < .15 and not leaked and choice.get('finish_reason') != 'length'),
                        repeated_5gram_fraction=repeated, leaked_control_tokens=leaked,
                        finish_reason=choice.get('finish_reason'), usage=data.get('usage'))
        except Exception as error:
            item.update(passed=False, error=str(error))
        item['seconds'] = time.monotonic()-start
        report['tests'].append(item)
        report['passed'] = all(t['passed'] for t in report['tests'])
        target.write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n')
        print(json.dumps(item, ensure_ascii=False), flush=True)
raise SystemExit(0 if report['passed'] else 1)
