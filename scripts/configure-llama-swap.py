#!/usr/bin/env python3
"""Generate configuration for upstream llama-swap; no proxy or scheduler code."""
import json
import argparse
import os
from pathlib import Path
import shlex
import subprocess

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--output', type=Path, default=ROOT/'.oracle/llama-swap.json')
args=parser.parse_args()
os.umask(0o077)
subprocess.run(['python3',str(ROOT/'scripts/configure-magnitude-profiles.py')],check=True)
mem_total=next(int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemTotal:'))
ram_gib=mem_total//(1024**3)
assert ram_gib>0,'Cannot determine physical RAM'
models={}
display_names={'inkling':'Inkling','qwen4':'Qwen 64K','flash-next':'Qwen Flash Next','minicpm5':'MiniCPM5','oracle-embedding':'Oracle Embeddings','minicpm-v':'MiniCPM-V','nanbeige':'Nanbeige','mirothinker':'MiroThinker','hy-mt2':'Hy-MT2','gemma4':'Gemma4','paddleocr':'PaddleOCR-VL','molmo3':'Molmo3','unlimited-svg':'Unlimited-SVG'}
def add(name,script,port,native,ram,context,modalities=None,gpu=False,embedding=False,engine='magnitude'):
    m={'name':display_names.get(name,name),'cmd':shlex.quote(str(ROOT/'scripts'/script)),
       'env':['ORACLE_MANAGED_PROXY=1'],
       'proxy':f'http://127.0.0.1:{port}'+('/inference' if gpu and engine=='magnitude' else ''),
       'checkEndpoint':'/v1/models' if gpu and engine=='magnitude' else '/health',
       'useModelName':native,'ttl':900 if not embedding else 0,
       'unloadTimeout':45,'capacities':{'ram_gib':ram},
       'capabilities':{'in':modalities or ['text'],'out':['text'],'tools':not embedding,'context':context,'disableAuto':True},
       'metadata':{'processor':'gpu' if gpu else 'cpu','context_length':context}}
    if gpu:
        m['capacities']['gpu_slots']=1
        if name!='inkling' and engine=='magnitude':m['capacities']['magnitude_primary_slots']=1
        m['env'].append('ORACLE_GPU_HOST_BUDGET_BYTES='+str(ram*1024**3))
        if name=='inkling':m['aliases']=[name+'-deep']
        if name=='qwen4':
            if engine=='magnitude':
                m['env'].append('ORACLE_MAGNITUDE_PRELOAD_MODEL='+native)
                m['env'].append('ORACLE_MAGNITUDE_CONTEXT=512k')
            m['ttl']=0
    if name in ['qwen4','chonk','inkling','flash-next']:
        m['capabilities']['reasoning']=True
        m['capabilities']['reasoning_efforts']=['low','high','max']
    if name in ['minicpm5','minicpm-v']:m['filters']={'setParams':{'chat_template_kwargs?':{'enable_thinking':False}}}
    if name == 'qwen4':m['filters']={'setParams':{'min_p':0.01,'presence_penalty':1.5}}
    if embedding:m['evict_cost']=100
    models[name]=m
inkling=json.loads((ROOT/'.oracle/registry/inkling-runtime.json').read_text())['runtime_model_id']
add('inkling','run-magnitude-inkling.sh',10106,inkling,10,65536,['text','image'],gpu=True)
qwen_pin=json.loads((ROOT/'config/qwen4.lock.json').read_text())
assert qwen_pin['runtime_target'].startswith('Gufo'), 'Owner-selected Qwen runtime must be Gufo'
add('qwen4','run-qwen-gufo.sh',10107,'qwen4',36,524288,['text','image'],gpu=True,engine='gufo')
models['qwen4']['env'].append('ORACLE_QWEN_SESSIONS=3')
add('chonk','run-chonk.sh',10132,'chonk',80,524288,gpu=True,engine='llama.cpp')
models['chonk']['name']='Nemo Chonk 64K'
models['chonk']['ttl']=0
add('minicpm5','run-minicpm5.sh',10101,'MiniCPM5-15B-A2.5B-Uncensored.Q4_K_M.gguf',23,524288)
add('oracle-embedding','run-embeddings.sh',10103,'oracle-embedding',3,2048,embedding=True)
minicpmv_registry=ROOT/'.oracle/registry/minicpmv-runtime.json'
if minicpmv_registry.exists() and json.loads(minicpmv_registry.read_text()).get('actual_inference_validated'):
    add('minicpm-v','run-minicpmv.sh',10105,'minicpm-v',7,262144,['text','image'])
nanbeige_registry=ROOT/'.oracle/registry/nanbeige-runtime.json'
if nanbeige_registry.exists() and json.loads(nanbeige_registry.read_text()).get('actual_inference_validated'):
    add('nanbeige','run-nanbeige.sh',10104,'nanbeige',16,262144)
    models['nanbeige']['metadata']['limitations']=json.loads(nanbeige_registry.read_text()).get('limitations',[])
miro_registry=ROOT/'.oracle/registry/mirothinker-heretic-q5.json'
if miro_registry.exists() and json.loads(miro_registry.read_text()).get('inference_validated'):
    add('mirothinker','run-mirothinker.sh',10121,'MiroThinker-1.7-mini-heretic.i1-Q5_K_M.gguf',22,262144)
hy_registry=ROOT/'.oracle/registry/hy-mt2-heretic-q5.json'
if hy_registry.exists() and json.loads(hy_registry.read_text()).get('inference_validated'):
    add('hy-mt2','run-hy-mt2.sh',10122,'Hy-MT2-30B-A3B-uncensored-heretic.i1-Q5_K_M.gguf',21,262144)
gemma_registry=ROOT/'.oracle/registry/gemma4-voidsip-qat-q4.json'
if gemma_registry.exists() and json.loads(gemma_registry.read_text()).get('inference_validated'):
    add('gemma4','run-gemma4.sh',10123,'Huihui-gemma-4-26B-A4B-abliterated-Q4_0.gguf',15,262144)
add('flux3','run-flux3-server.sh',10129,'FLUX-3-Image-Klein-Q8_0.gguf',8,2048,['text'],embedding=False)
models['flux3']['checkEndpoint']='/'
add('paddleocr','run-paddleocr.sh',10124,'PaddleOCR-VL-1.8-GGUF.gguf',3,262144,['text','image'])
add('molmo3','run-molmo3.sh',10125,'molmo3-4b-text-Q8_0.gguf',6,262144,['text','image'])
add('unlimited-svg','run-unlimited-svg.sh',10126,'Unlimited-SVG-Q8_0.gguf',5,262144,['text','image'])
models['unlimited-svg']['filters']={'setParams':{'temperature':0.3}}
flash_registry=ROOT/'.oracle/registry/flash-next-runtime.json'
if flash_registry.exists():
    flash=json.loads(flash_registry.read_text())
    add('flash-next','run-magnitude.sh',10100,flash['runtime_model_id'],32,262144,['text','image'],gpu=True)
    models['flash-next']['unlisted']=not flash.get('actual_inference_validated',False)
origins=['http://127.0.0.1:3000']
status=ROOT/'.oracle/tailscale-status.json'
if status.exists():
    host=json.loads(status.read_text()).get('Self',{}).get('DNSName','').rstrip('.')
    if host:origins.append('https://'+host)
# Owner-selected authentication: loopback listener behind private Tailscale
# Serve. Tailscale device/SSO access is the boundary; no second client secret.
groups={
    'gpu-primary':{'persistent':True,'swap':True,'exclusive':False,'members':[n for n in ('qwen4','chonk','flash-next') if n in models]},
    'bonus':{'persistent':False,'swap':True,'exclusive':False,'members':[n for n in models if n not in ('qwen4','chonk','flash-next','oracle-embedding')]},
    'support':{'persistent':True,'swap':False,'exclusive':False,'members':['oracle-embedding']},
}
configuration={'apiKeys':[],'healthCheckTimeout':180,
    'hooks':{'on_startup':{'preload':['qwen4']}},
    'logToStdout':'proxy','captureBuffer':0,'maxRequestBodyMB':32,
    'store':{'path':str(ROOT/'.oracle/state/llama-swap.sqlite'),'persistCaptures':False},
    'security':{'cors':{'allowedOrigins':origins}},
    # Qwen starts at boot; Qwen and Chonk swap within gpu-primary. Inkling joins the same
    # evictable group as on-demand models; no special eviction cost or preload.
    'routing':{'router':{'use':'group','settings':{'groups':groups}}},'models':models}
(ROOT/'.oracle/state').mkdir(parents=True,exist_ok=True)
target=args.output
content=json.dumps(configuration,indent=2)+'\n'
if not target.exists() or target.read_text()!=content:
    temporary=target.with_suffix('.json.tmp')
    temporary.write_text(content)
    temporary.replace(target)
print(json.dumps({'routing_mode':'protected-native-groups','physical_ram_gib':ram_gib,'bonus_models_run_one_at_a_time':True,'models':list(models)},indent=2))
