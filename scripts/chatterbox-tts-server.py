#!/usr/bin/env python3
"""Resemble AI Chatterbox zero-shot voice-cloning TTS server (loopback only).

POST /tts {"text": str, "ref_audio_path": str, "exaggeration"?: float,
           "speed"?: float} -> audio/wav bytes
GET /health -> ok
Clones timbre AND accent from a short reference; exaggeration drives emotion.
"""
import json
import os
import tempfile
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST, PORT = '127.0.0.1', 8090

import torch
import soundfile as sf

import chatterbox.tts as ct

DEVICE = 'cuda' if torch.cuda.is_available() else 'cpu'
print('Loading Chatterbox on', DEVICE, flush=True)
MODEL = ct.ChatterboxTTS.from_pretrained(device=DEVICE)
print('Chatterbox ready', flush=True)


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
            # normalize any format to wav (chatterbox resamples internally but wants readable input)
            if not ref.lower().endswith('.wav'):
                wav = tempfile.mktemp(suffix='.wav')
                subprocess_run(['ffmpeg', '-y', '-v', 'error', '-i', ref, '-ar', '24000', '-ac', '1', wav])
                if tmp:
                    os.unlink(tmp)
                ref = wav
            out_wav = tempfile.mktemp(suffix='.wav')
            wav = MODEL.generate(text, audio_prompt_path=ref,
                                 exaggeration=float(body.get('exaggeration') or 0.55))
            sf.write(out_wav, wav.squeeze().numpy(), MODEL.sr)
            with open(out_wav, 'rb') as fh:
                data = fh.read()
            os.unlink(out_wav)
        except Exception as exc:  # noqa: BLE001
            payload = ('chatterbox tts failed: %s' % exc).encode()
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


def subprocess_run(cmd):
    import subprocess
    subprocess.run(cmd, check=True, timeout=120)


if __name__ == '__main__':
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()