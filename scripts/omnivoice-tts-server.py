#!/usr/bin/env python3
"""OmniVoice TTS / voice-cloning (dubbing) HTTP server, loopback only.

Mirrors the pinned YuE2 service pattern: one model resident, tiny stdlib API.
POST /tts  {"text": str, "ref_audio_url"?: str, "ref_text"?: str,
            "instruct"?: str, "language"?: str}  ->  audio/wav bytes
GET  /health -> ok

Voice modes (OmniVoice.generate): reference audio clones a voice (dubbing),
"instruct" designs a voice from a text description, neither picks automatically.
"""
import io
import json
import os
import tempfile
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = os.environ.get('ORACLE_TTS_HOST', '127.0.0.1')
PORT = int(os.environ.get('ORACLE_TTS_PORT', '8086'))

from omnivoice import OmniVoice  # noqa: E402
import soundfile as sf  # noqa: E402

print('loading OmniVoice on cpu ...', flush=True)
MODEL = OmniVoice.from_pretrained('k2-fsa/OmniVoice', device_map='cpu')
print('OmniVoice ready, sampling_rate=', MODEL.sampling_rate, flush=True)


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
            ref_audio = body.get('ref_audio_url')
            ref_path = body.get('ref_audio_path')
            tmp = None
            if ref_path:
                # Host-local file already resolved by the caller (WebUI upload
                # lives at a predictable mount); avoids auth'd URL fetches.
                if not os.path.isfile(ref_path):
                    raise FileNotFoundError('ref_audio_path missing: %s' % ref_path)
            elif ref_audio:
                fd, tmp = tempfile.mkstemp(suffix='.bin')
                with os.fdopen(fd, 'wb') as f:
                    with urllib.request.urlopen(ref_audio, timeout=120) as r:
                        f.write(r.read())
            audio = MODEL.generate(
                text=text,
                ref_audio=tmp,
                ref_text=body.get('ref_text'),
                instruct=body.get('instruct'),
                language=body.get('language'),
            )[0]
            if tmp:
                os.unlink(tmp)
            buf = io.BytesIO()
            sf.write(buf, audio, MODEL.sampling_rate, format='WAV')
            data = buf.getvalue()
        except Exception as exc:  # noqa: BLE001
            payload = ('tts failed: %s' % exc).encode()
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
