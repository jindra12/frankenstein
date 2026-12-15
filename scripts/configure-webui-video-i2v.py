#!/usr/bin/env python3
"""Register the Wan2.2 TI2V-5B image-to-video connection (wan-ti2v-i2v) in the
WebUI videos.connections config, with a LoadImage node mapped for WebUI's
'first frame' image injection. Idempotent; preserves prior state via backup.

Workflow verified against ComfyUI directly (prompt 5aa5e6a0): GGUF quant of
ti2v-5b fails UnetLoaderGGUF with a patch_embedding mismatch (documented), so
this uses wan2.2_ti2v_5B_fp16.safetensors through core UNETLoader.
"""
import json
import os
from pathlib import Path
import sqlite3
import time
import uuid

root = Path(__file__).resolve().parents[1]
os.umask(0o077)
p = root / '.oracle/webui-data/webui.db'
if not p.exists():
    raise SystemExit('webui.db missing')

COMFYUI_URL = 'http://localhost:8188'

workflow = {
    "1": {"inputs": {"unet_name": "wan2.2_ti2v_5B_fp16.safetensors", "weight_dtype": "default"},
          "class_type": "UNETLoader"},
    "2": {"inputs": {"clip_name": "umt5-xxl-wan.gguf", "type": "wan"}, "class_type": "CLIPLoaderGGUF"},
    "3": {"inputs": {"vae_name": "wan2.2-vae.safetensors"}, "class_type": "VAELoader"},
    "4": {"inputs": {"image": "input_reference"}, "class_type": "LoadImage"},
    "5": {"inputs": {"text": "", "clip": ["2", 0]}, "class_type": "CLIPTextEncode"},
    "6": {"inputs": {"text": "blurry, low quality, distorted, static", "clip": ["2", 0]},
          "class_type": "CLIPTextEncode"},
    "7": {"inputs": {"vae": ["3", 0], "width": 704, "height": 480, "length": 49,
                     "batch_size": 1, "start_image": ["4", 0]},
          "class_type": "Wan22ImageToVideoLatent"},
    "8": {"inputs": {"shift": 5.0, "model": ["1", 0]}, "class_type": "ModelSamplingSD3"},
    "9": {"inputs": {"model": ["8", 0], "positive": ["5", 0], "negative": ["6", 0],
                     "latent_image": ["7", 0], "seed": 0, "steps": 25, "cfg": 5.0,
                     "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0},
          "class_type": "KSampler"},
    "10": {"inputs": {"samples": ["9", 0], "vae": ["3", 0]}, "class_type": "VAEDecode"},
    "11": {"inputs": {"fps": 24, "images": ["10", 0]}, "class_type": "CreateVideo"},
    "12": {"inputs": {"filename_prefix": "wan-ti2v-i2v", "format": "auto", "codec": "auto",
                      "video": ["11", 0]}, "class_type": "SaveVideo"},
}

nodes = [
    {'type': 'model', 'key': 'unet_name', 'node_ids': ['1']},
    {'type': 'prompt', 'key': 'text', 'node_ids': ['5']},
    {'type': 'negative_prompt', 'key': 'text', 'node_ids': ['6']},
    {'type': 'image', 'key': 'image', 'node_ids': ['4']},
    {'type': 'width', 'key': 'width', 'node_ids': ['7']},
    {'type': 'height', 'key': 'height', 'node_ids': ['7']},
    {'type': 'length', 'key': 'length', 'node_ids': ['7']},
    {'type': 'seed', 'key': 'seed', 'node_ids': ['9']},
]

conn = sqlite3.connect(p, timeout=30)
cursor = conn.cursor()
now_ms = int(time.time() * 1000)

row = cursor.execute('SELECT value FROM config WHERE key=?', ('videos.connections',)).fetchone()
conns = json.loads(row[0]) if row and row[0] else []

backup_dir = root / '.oracle/backups'
backup_dir.mkdir(parents=True, exist_ok=True)
(backup_dir / 'webui-video-i2v-config.json').write_text(json.dumps(conns, indent=2))

def factory(cid):
    return {
        "id": cid, "name": "wan-ti2v-i2v", "type": "comfyui",
        "url": COMFYUI_URL, "key": "",
        "config": {
            "enable": True,
            "model_ids": ["wan2.2_ti2v_5B_fp16.safetensors"],
            "access_grants": [{"principal_type": "user", "principal_id": "*", "permission": "read"}],
            "auth_type": "none", "headers": {},
            "size": "704x480", "seconds": 2, "fps": 24.0,
            "workflow": json.dumps(workflow), "nodes": nodes, "params": {},
        },
    }

target = next((c for c in conns if c.get('name') == 'wan-ti2v-i2v'), None)
if target is None:
    target = factory(str(uuid.uuid4()))
    conns.append(target)
else:
    fresh = factory(target['id'])
    target.update(fresh)

with conn:
    cursor.execute('''INSERT INTO config(key, value, updated_at) VALUES (?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at''',
        ('videos.connections', json.dumps(conns), now_ms))
conn.close()
print('wan-ti2v-i2v connection:', target['id'], '| total video connections:', len(conns))