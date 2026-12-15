#!/usr/bin/env python3
"""F5-TTS zero-shot voice-cloning TTS server (loopback only).

POST /tts {"text": str, "ref_audio_path"?: str, "ref_audio_url"?: str,
           "ref_text": str, "speed"?: float} -> audio/wav bytes
GET /health -> ok
Clones timbre AND prosody from the reference clip; speed natively controls
cadence without time-stretch artifacts.
"""
import io
import json
import os
import tempfile
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST, PORT = '127.0.0.1', 8089

import torch
import numpy as np
import soundfile as sf

# torchaudio 2.x routes decoding through torchcodec, whose shared libs don't
# resolve in this venv; soundfile handles the WAV refs we produce ourselves.
def _sf_load(path, **kw):
    data, sr = sf.read(path, dtype='float32', always_2d=True)
    return torch.from_numpy(data.T), sr

import torchaudio
torchaudio.load = _sf_load

from f5_tts.api import F5TTS

DEVICE = 'cuda' if torch.cuda.is_available() else 'cpu'
print('Loading F5-TTS on', DEVICE, flush=True)
MODEL = F5TTS(device=DEVICE)
print('F5 ready', flush=True)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print('%s %s' % (self.address_string(), fmt % args), flush=True)

    def do_GET(self):
        if self.path == '/health':
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            self.wfile.write(b'ok')
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path != '/tts':
            self.send_response(404)
            self.end_headers()
            return
        try:
            body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))))
            text = body['text']
            ref = body.get('ref_audio_path')
            tmp = None
            if not ref:
                url = body.get('ref_audio_url')
                if not url:
                    raise ValueError('need ref_audio_path or ref_audio_url')
                fd, tmp = tempfile.mkstemp(suffix='.bin')
                with os.fdopen(fd, 'wb') as f:
                    with urllib.request.urlopen(url, timeout=120) as r:
                        f.write(r.read())
                ref = tmp
            # soundfile only reads WAV; normalize any reference first.
            if not ref.lower().endswith('.wav'):
                import subprocess
                wav = tempfile.mktemp(suffix='.wav')
                subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', ref, '-ar', '24000', '-ac', '1', wav],
                               check=True, timeout=120)
                if tmp:
                    os.unlink(tmp)
                ref = wav
            out_wav = tempfile.mktemp(suffix='.wav')
            MODEL.infer(ref_file=ref, ref_text=body.get('ref_text') or '',
                        gen_text=text, speed=float(body.get('speed') or 1.0),
                        cfg_strength=float(body.get('cfg') or 2.75),
                        cross_fade_duration=0.0,
                        file_wave=out_wav, show_info=lambda *a, **k: None)
            with open(out_wav, 'rb') as fh:
                data = fh.read()
            os.unlink(out_wav)
        except Exception as exc:  # noqa: BLE001
            payload = ('f5 tts failed: %s' % exc).encode()
            self.send_response(500)
            self.send_header('Content-Type', 'text/plain')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        self.send_response(200)
        self.send_header('Content-Type', 'audio/wav')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == '__main__':
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()