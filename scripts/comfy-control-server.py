#!/usr/bin/env python3
"""ComfyUI power control bridge, loopback only (host side).

The WebUI container cannot touch systemd, so media tools call this tiny HTTP
bridge to kill/start the ComfyUI service:
  GET  /health            -> ok
  GET  /status            -> {"running": bool}   (True iff :8188 answers)
  POST /kill              -> runs scripts/comfyui-kill.sh
  POST /start             -> runs scripts/comfyui-start.sh (blocks until API up or fails)
"""
import json
import subprocess
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST, PORT = '127.0.0.1', 8091


def _comfy_up() -> bool:
    try:
        with urllib.request.urlopen('http://127.0.0.1:8188/system_stats', timeout=3):
            return True
    except Exception:
        return False


def _run(script: str, timeout: int = 1800) -> tuple[int, str]:
    p = subprocess.run(['bash', str(ROOT / 'scripts' / script)],
                       capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr)[-4000:]


DEEP_RESEARCH_PROMPT = """You are the Oracle deep-research orchestrator. Research this thoroughly using GitHub/web search and your own reasoning: {topic}

Use max reasoning for the coordinator and every reasoning-capable Copilot subagent.
Deep research runs on Qwen (oracle/qwen4-deep); never use Chonk for research sessions.
Read .github/skills/deep-research/SKILL.md before starting. Keep worker concurrency
unchanged and keep briefs lean. Ground first in the local knowledge base: call
oracle_rag_search (or grep docs/) for anything about this installation before web
research, and cite the doc sources; if it has no answer, say so instead of guessing.
Consult MiroThinker only through
scripts/oracle-research.py (64K input budget), never its raw completion endpoint.
Use hy-mt2 for translation (32K input budget). Unload CPU specialists when done.
Deliver one synthesized, sourced report at the end."""


def _deep_research(topic: str) -> tuple[int, str]:
    prompt = DEEP_RESEARCH_PROMPT.format(topic=topic)
    p = subprocess.run([str(ROOT / 'scripts/run-deep-research.sh'), '-p', prompt, '--allow-all'],
                       capture_output=True, text=True, timeout=5400, cwd=str(ROOT))
    return p.returncode, (p.stdout + ('\n' + p.stderr if p.stderr else ''))[-8000:]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print('%s %s' % (self.address_string(), fmt % args), flush=True)

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == '/health':
            self._json(200, {'ok': True})
        elif self.path == '/status':
            self._json(200, {'running': _comfy_up()})
        elif self.path == '/deep-research':
            self._json(405, {'error': 'use POST with {"topic": "..."}'})
        else:
            self._json(404, {'error': 'not found'})

    def do_POST(self):
        if self.path == '/deep-research':
            length = int(self.headers.get('Content-Length', 0))
            topic = json.loads(self.rfile.read(length) or b'{}').get('topic', '').strip()
            if not topic:
                self._json(400, {'rc': -1, 'output': 'missing topic'})
                return
            try:
                code, out = _deep_research(topic)
                self._json(200 if code == 0 else 500, {'rc': code, 'output': out})
            except subprocess.TimeoutExpired:
                self._json(500, {'rc': -1, 'output': 'deep research timed out (90min)'})
            except Exception as e:
                self._json(500, {'rc': -1, 'output': str(e)})
            return
        if self.path == '/email':
            length = int(self.headers.get('Content-Length', 0))
            data = json.loads(self.rfile.read(length) or b'{}')
            to = (data.get('to') or '').strip()
            subject = (data.get('subject') or '').strip()
            body = data.get('body') or ''
            if not to or '@' not in to:
                self._json(400, {'rc': -1, 'output': 'missing/invalid to'})
                return
            proc = subprocess.run(['/usr/sbin/sendmail', '-t'], input=(
                f'To: {to}\nFrom: frankenstein@oracle-prague.tail07fa76.ts.net\n'
                f'Subject: {subject}\nContent-Type: text/plain; charset=utf-8\n\n{body}'),
                capture_output=True, text=True, timeout=30)
            ok = proc.returncode == 0
            self._json(200 if ok else 500,
                       {'rc': proc.returncode, 'output': (proc.stdout + proc.stderr)[-2000:] or 'queued'})
            return
        if self.path == '/tasks':
            length = int(self.headers.get('Content-Length', 0))
            data = json.loads(self.rfile.read(length) or b'{}')
            cmd = (data.get('cmd') or 'list').strip()
            argv = [str(ROOT / 'scripts' / 'brief-tasks.py'), cmd]
            tid = str(data.get('id') or '')
            if cmd in ('edit', 'remove', 'run') and tid:
                argv.append(tid)
                if data.get('force'):
                    argv.append('--force')
            if data.get('name'):
                argv.append(str(data['name']))  # positional for add
            for key in ('at', 'topic'):
                if data.get(key):
                    argv += [f'--{key}', str(data[key])]
            if cmd == 'add' and tid:
                argv += ['--id', tid]
            if cmd == 'edit' and data.get('disabled') is not None:
                argv.append('--disabled' if data['disabled'] else '--enabled')
            try:
                p = subprocess.run(argv, capture_output=True, text=True, timeout=3700)
                self._json(200 if p.returncode == 0 else 500,
                           {'rc': p.returncode, 'output': (p.stdout + p.stderr)[-4000:]})
            except Exception as e:
                self._json(500, {'rc': -1, 'output': str(e)})
            return
        if self.path not in ('/kill', '/start'):
            self._json(404, {'error': 'not found'})
            return
        script = 'comfyui-kill.sh' if self.path == '/kill' else 'comfyui-start.sh'
        try:
            code, out = _run(script)
            self._json(200 if code == 0 else 500,
                       {'rc': code, 'output': out, 'running': _comfy_up()})
        except subprocess.TimeoutExpired:
            self._json(500, {'rc': -1, 'output': f'{script} timed out'})
        except Exception as e:
            self._json(500, {'rc': -1, 'output': str(e)})


if __name__ == '__main__':
    print(f'oracle comfy-control bridge on {HOST}:{PORT}', flush=True)
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()