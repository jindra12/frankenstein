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

WHISPER_PY = '/home/jan/frankenstein/.oracle/runtimes/whisper-asr/bin/python'

# Word-timestamped ASR via the dedicated whisper runtime; returns [{w,s,e}].
_ASR_SCRIPT = r'''
import sys, json, numpy as np
pcm, out = sys.argv[1], sys.argv[2]
audio = np.fromfile(pcm, dtype=np.int16).astype(np.float32) / 32768.0
from faster_whisper import WhisperModel
m = WhisperModel("base.en", device="cpu", compute_type="int8")
segs, _ = m.transcribe(audio, word_timestamps=True)
words = [{"w": w.word.strip(), "s": float(w.start), "e": float(w.end)}
         for s in segs for w in s.words]
json.dump(words, open(out, "w"))
'''


def _asr_words(wav_path):
    import subprocess
    pcm = tempfile.mktemp(suffix='.pcm')
    outj = tempfile.mktemp(suffix='.json')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', wav_path,
                    '-f', 's16le', '-ar', '16000', '-ac', '1', pcm], check=True, timeout=120)
    subprocess.run([WHISPER_PY, '-c', _ASR_SCRIPT, pcm, outj], check=True, timeout=300)
    os.unlink(pcm)
    words = json.load(open(outj))
    os.unlink(outj)
    return words


def _norm(s):
    return ''.join(c for c in s.lower() if c.isalnum())


def _pace_fix(wav_in, text, atempo=0.85, lead=0.5):
    """Remove the reference tail phrase F5 bakes into the output intro, stretch
    punctuation pauses, and slow delivery — the observed fix for long-reference
    clones coming out rushed with bleed-through."""
    import re
    import subprocess
    words = _asr_words(wav_in)
    data, sr = sf.read(wav_in, dtype='float32')
    if data.ndim > 1:
        data = data[:, 0]
    wt = [_norm(w['w']) for w in words]

    def _tm(a, b):
        # Exact match, or substring only for reasonably long tokens — bare
        # fragments ('at' in 'that') caused false boundary hits.
        return bool(a) and bool(b) and (a == b or (min(len(a), len(b)) >= 4 and (a in b or b in a)))

    def find(tok_set, start_idx):
        for i in range(start_idx, len(words)):
            if any(_tm(wt[i], t) for t in tok_set):
                return i
        return None

    toks = [_norm(t) for t in re.findall(r"[\w']+", text)]
    first = set(toks[:3])
    # Trim everything before the target text actually starts (reference bleed).
    cut = 0
    idx = find(first, 0)
    if idx is not None and words[idx]['s'] > 0.1:
        cut = max(0, int((words[idx]['s'] - 0.05) * sr))
    else:
        # Fallback: cut at the first real pause within the first 3.5s.
        frame = int(0.05 * sr)
        nframes = min(len(data), int(3.5 * sr)) // frame
        rms = np.array([np.sqrt((data[i * frame:(i + 1) * frame] ** 2).mean()) for i in range(nframes)])
        loud_thr = max(0.02, rms.max() * 0.15)
        loud = np.where(rms >= loud_thr)[0]
        quiet = np.where(rms < loud_thr)[0]
        if len(loud) and len(quiet):
            after = quiet[quiet > loud[-1]]
            if len(after):
                cut = int(after[0] * frame)

    # Sentence splits -> pause gaps (ellipses get extra room).
    pieces_sents = re.split(r'\.\.\.|[.!?]+', text)
    sents = [s for s in pieces_sents if _norm(s)]
    bounds = []  # (start_sample, end_sample, gap_after)
    pos = idx if idx is not None else 0
    for si, s in enumerate(sents):
        stoks = set(t for t in (_norm(x) for x in re.findall(r"[\w']+", s)) if t)
        j = find(stoks, pos)
        if j is None:
            continue
        k = j
        # extend to this sentence's last matched token
        for jj in range(j + 1, min(j + 40, len(words))):
            if any(_tm(wt[jj], t) for t in stoks):
                k = jj
        ell = '...' in pieces_sents[si] and si < len(pieces_sents) - 1
        bounds.append((int(words[j]['s'] * sr), int(words[k]['e'] * sr), 0.9 if ell else 0.55))
        pos = k + 1
    if not bounds:
        bounds = [(cut, len(data), 0.0)]

    sil = lambda sec: np.zeros(int(sec * sr), dtype=np.float32)
    parts = [sil(lead)]
    for bi, (a, b, gap) in enumerate(bounds):
        parts.append(data[a:b])
        if bi < len(bounds) - 1 and gap:
            parts.append(sil(gap))
    # Keep anything after the last matched sentence boundary.
    tail_start = bounds[-1][1]
    if tail_start < len(data):
        parts.append(data[tail_start:])
    stitched = tempfile.mktemp(suffix='.wav')
    sf.write(stitched, np.concatenate(parts), sr)
    outp = tempfile.mktemp(suffix='.wav')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', stitched,
                    '-af', 'atempo=%.2f' % max(0.5, min(1.5, atempo)), outp], check=True, timeout=120)
    os.unlink(stitched)
    with open(outp, 'rb') as fh:
        paced = fh.read()
    os.unlink(outp)
    return paced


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
            # Post-process clones: trim reference bleed, stretch pauses, slow down.
            paced = None
            try:
                paced = _pace_fix(out_wav, text, atempo=float(body.get('atempo') or 0.85))
                if paced and len(paced) <= 4000:
                    paced = None
            except Exception as exc:  # noqa: BLE001
                print('pace-fix skipped: %s' % exc, flush=True)
            if paced:
                data = paced
            else:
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