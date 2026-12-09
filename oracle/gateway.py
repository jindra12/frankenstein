#!/usr/bin/env python3
"""Authenticated loopback gateway for the validated local model backends."""
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import subprocess
import threading
import time
import urllib.error
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
STATE=ROOT/'.oracle'
os.umask(0o077)
secret_path=STATE/'secrets/oracle-api-key'
secret_path.parent.mkdir(parents=True,exist_ok=True)
if not secret_path.exists():secret_path.write_text(secrets.token_hex(32)+'\n')
API_KEY=secret_path.read_text().strip()
assert len(API_KEY)>=32 and secret_path.stat().st_mode & 0o077 == 0
LOCKS={processor:threading.Lock() for processor in ['cpu','gpu','npu']}
REQUESTS=threading.BoundedSemaphore(8)


def models():
    inkling=json.loads((STATE/'registry/inkling-runtime.json').read_text())['runtime_model_id']
    return {
        'inkling':{'backend':'http://127.0.0.1:10100/inference/v1','native':inkling,
                   'processor':'gpu','context':65536,'unit':'oracle-magnitude.service'},
        'minicpm5':{'backend':'http://127.0.0.1:10101/v1',
                    'native':'MiniCPM5-15B-A2.5B-Uncensored.Q4_K_M.gguf',
                    'processor':'cpu','context':4096,'unit':'oracle-minicpm5.service',
                    'key_file':STATE/'secrets/minicpm5-api-key'},
        'gpt-oss':{'backend':'http://127.0.0.1:10102/v1','native':'gpt-oss-heretic-npu:local',
                   'processor':'npu','context':32768,'unit':'oracle-gpt-oss.service'}}


def ensure_backend(model):
    headers={}
    if model.get('key_file'):headers['Authorization']='Bearer '+model['key_file'].read_text().strip()
    deadline=time.monotonic()+180
    requested=False
    while True:
        try:
            request=urllib.request.Request(model['backend']+'/models',headers=headers)
            with urllib.request.urlopen(request,timeout=2) as response:
                if response.status==200:return
        except (urllib.error.URLError,TimeoutError):
            if not requested:
                result=subprocess.run(['systemctl','--no-ask-password','start','--no-block',model['unit']],
                                      stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
                if result.returncode:raise urllib.error.URLError('Managed model startup unavailable')
                requested=True
        if time.monotonic()>=deadline:raise urllib.error.URLError('Backend startup timed out')
        time.sleep(0.25)


class Handler(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'

    def log_message(self,format,*args):
        # Never log headers, bodies, API keys or conversation content.
        pass

    def reply(self,status,data):
        body=json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.end_headers();self.wfile.write(body)

    def authenticated(self):
        supplied=self.headers.get('Authorization','')
        if not hmac.compare_digest(supplied.encode('utf-8'),('Bearer '+API_KEY).encode('ascii')):
            self.reply(401,{'error':{'message':'Valid API key required','type':'authentication_error'}})
            return False
        return True

    def do_GET(self):
        if self.path=='/health':
            self.reply(200,{'status':'ready','scope':'gateway only; model readiness is checked by inference'})
            return
        if not self.authenticated():return
        if self.path.rstrip('/')=='/v1/models':
            self.reply(200,{'object':'list','data':[{'id':name,'object':'model','owned_by':'oracle-local',
                        'context_length':model['context'],'processor':model['processor']}
                       for name,model in models().items()]})
        else:self.reply(404,{'error':{'message':'Unknown endpoint'}})

    def do_POST(self):
        if not self.authenticated():return
        if not REQUESTS.acquire(blocking=False):
            self.reply(503,{'error':{'message':'Request capacity reached; retry later'}});return
        try:self.proxy_post()
        finally:REQUESTS.release()

    def proxy_post(self):
        if self.path not in ['/v1/chat/completions','/v1/responses','/v1/embeddings']:
            self.reply(404,{'error':{'message':'Unknown endpoint'}});return
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=32*1024**2:raise ValueError('Body must be between 1 byte and 32MiB')
            body=json.loads(self.rfile.read(size))
            if not isinstance(body,dict):raise ValueError('JSON body must be an object')
            name=body.get('model')
            model=models().get(name)
            if not model:
                self.reply(404,{'error':{'message':'Model is not installed and validated','param':'model'}});return
            if self.path=='/v1/embeddings':
                self.reply(503,{'error':{'message':'Embedding runtime has not been installed and validated'}});return
            body['model']=model['native']
            headers={'Content-Type':'application/json'}
            if model.get('key_file'):headers['Authorization']='Bearer '+model['key_file'].read_text().strip()
            target=model['backend']+self.path.removeprefix('/v1')
            # Serialize each processor while allowing independent CPU/GPU/NPU work.
            with LOCKS[model['processor']]:
                ensure_backend(model)
                request=urllib.request.Request(target,data=json.dumps(body).encode(),headers=headers)
                with urllib.request.urlopen(request,timeout=600) as response:
                    if body.get('stream'):
                        self.send_response(response.status)
                        self.send_header('Content-Type',response.headers.get('Content-Type','text/event-stream'))
                        self.send_header('Cache-Control','no-cache')
                        self.send_header('Connection','close')
                        self.end_headers();self.close_connection=True
                        for line in response:
                            self.wfile.write(line);self.wfile.flush()
                    else:self.reply(response.status,json.load(response))
        except urllib.error.HTTPError as error:
            data=error.read()
            try:parsed=json.loads(data)
            except json.JSONDecodeError:parsed={'error':{'message':'Backend request failed','status':error.code}}
            self.reply(error.code,parsed)
        except urllib.error.URLError:
            self.reply(503,{'error':{'message':'Model backend unavailable; managed startup is pending'}})
        except (ValueError,TypeError) as error:
            self.reply(400,{'error':{'message':str(error)}})
        except (BrokenPipeError,ConnectionResetError):
            pass


if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',10110),Handler)
    server.daemon_threads=True
    print('Oracle gateway listening on 127.0.0.1:10110; API key required',flush=True)
    server.serve_forever()
