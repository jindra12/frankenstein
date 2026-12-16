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


def _run(script: str) -> tuple[int, str]:
    p = subprocess.run(['bash', str(ROOT / 'scripts' / script)],
                       capture_output=True, text=True, timeout=1800)
    return p.returncode, (p.stdout + p.stderr)[-4000:]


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
        else:
            self._json(404, {'error': 'not found'})

    def do_POST(self):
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