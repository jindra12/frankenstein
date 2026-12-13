#!/usr/bin/env python3
"""Configure WebUI media generation connections to ComfyUI backend.

Sets up FLUX-3 image generation and Wan2.2 video generation with proper
workflow node mappings for dynamic prompt/model/size injection.
Preserves prior configuration with backup.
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
    raise SystemExit(0)

# Backup existing configuration
backup_dir = root / '.oracle/backups'
backup_dir.mkdir(parents=True, exist_ok=True)
backup_file = backup_dir / 'webui-media-config.json'

conn = sqlite3.connect(p, timeout=30)
cursor = conn.cursor()

# Backup current state
backup_data = {}
for key in ['images.connections', 'videos.connections', 'image_generation.default_model', 
            'video_generation.default_model', 'image_generation.enable', 'video_generation.enable']:
    row = cursor.execute('SELECT value, updated_at FROM config WHERE key=?', (key,)).fetchone()
    backup_data[key] = row

if not backup_file.exists():
    backup_file.write_text(json.dumps(backup_data, indent=2) + '\n')

# ComfyUI backend configuration
COMFYUI_URL = 'http://localhost:8188'
COMFYUI_KEY = ''  # No authentication required for local loopback

# ============================================================================
# IMAGE GENERATION: FLUX-3 Workflow
# ============================================================================
flux3_workflow = {
    "1": {
        "inputs": {"unet_name": "FLUX-3-Image-Klein-Q8_0.gguf"},
        "class_type": "UnetLoaderGGUF",
        "_meta": {"title": "Load FLUX-3 Diffusion Model"}
    },
    "2": {
        "inputs": {
            "clip_name": "qwen3vl_4b_int8_convrot.safetensors",
            "type": "flux3"
        },
        "class_type": "CLIPLoader",
        "_meta": {"title": "Load Text Encoder"}
    },
    "3": {
        "inputs": {"vae_name": "ae.safetensors"},
        "class_type": "VAELoader",
        "_meta": {"title": "Load VAE"}
    },
    "4": {
        "inputs": {"text": "", "clip": ["2", 0]},
        "class_type": "CLIPTextEncode",
        "_meta": {"title": "Positive Prompt"}
    },
    "5": {
        "inputs": {"text": "", "clip": ["2", 0]},
        "class_type": "CLIPTextEncode",
        "_meta": {"title": "Negative Prompt"}
    },
    "6": {
        "inputs": {"width": 1024, "height": 1024, "batch_size": 1},
        "class_type": "EmptyFlux2LatentImage",
        "_meta": {"title": "Empty Latent Image"}
    },
    "7": {
        "inputs": {"sampler_name": "euler"},
        "class_type": "KSamplerSelect",
        "_meta": {"title": "Sampler Selection"}
    },
    "8": {
        "inputs": {"steps": 20, "width": 1024, "height": 1024},
        "class_type": "Flux2Scheduler",
        "_meta": {"title": "FLUX Scheduler"}
    },
    "9": {
        "inputs": {"cfg": 5.0, "model": ["1", 0], "positive": ["4", 0], "negative": ["5", 0]},
        "class_type": "CFGGuider",
        "_meta": {"title": "CFG Guider"}
    },
    "10": {
        "inputs": {
            "noise": ["11", 0],
            "guider": ["9", 0],
            "sampler": ["7", 0],
            "sigmas": ["8", 0],
            "latent_image": ["6", 0]
        },
        "class_type": "SamplerCustomAdvanced",
        "_meta": {"title": "Advanced Sampler"}
    },
    "11": {
        "inputs": {"noise_seed": 0},
        "class_type": "RandomNoise",
        "_meta": {"title": "Random Noise"}
    },
    "12": {
        "inputs": {"samples": ["10", 0], "vae": ["3", 0]},
        "class_type": "VAEDecode",
        "_meta": {"title": "VAE Decode"}
    },
    "13": {
        "inputs": {"filename_prefix": "ComfyUI", "images": ["12", 0]},
        "class_type": "SaveImage",
        "_meta": {"title": "Save Image"}
    }
}

# Node mappings for dynamic injection
flux3_nodes = [
    {"type": "model", "key": "unet_name", "node_ids": ["1"]},
    {"type": "prompt", "key": "text", "node_ids": ["4"]},
    {"type": "negative_prompt", "key": "text", "node_ids": ["5"]},
    {"type": "width", "key": "width", "node_ids": ["6", "8"]},
    {"type": "height", "key": "height", "node_ids": ["6", "8"]},
    {"type": "seed", "key": "noise_seed", "node_ids": ["11"]},
    {"type": "steps", "key": "steps", "node_ids": ["8"]}
]

# ============================================================================
# VIDEO GENERATION: Wan2.2 Workflow
# ============================================================================
wan22_workflow = {
    "1": {
        "inputs": {"unet_name": "wan2.2_ti2v_5B_fp16.safetensors", "weight_dtype": "default"},
        "class_type": "UNETLoader",
        "_meta": {"title": "Load Wan2.2 Model"}
    },
    "2": {
        "inputs": {"clip_name": "umt5-xxl-wan.gguf", "type": "wan"},
        "class_type": "CLIPLoaderGGUF",
        "_meta": {"title": "Load Text Encoder"}
    },
    "3": {
        "inputs": {"vae_name": "wan2.2-vae.safetensors"},
        "class_type": "VAELoader",
        "_meta": {"title": "Load VAE"}
    },
    "4": {
        "inputs": {"text": "", "clip": ["2", 0]},
        "class_type": "CLIPTextEncode",
        "_meta": {"title": "Positive Prompt"}
    },
    "5": {
        "inputs": {"text": "blurry, low quality, distorted, ugly", "clip": ["2", 0]},
        "class_type": "CLIPTextEncode",
        "_meta": {"title": "Negative Prompt"}
    },
    "6": {
        "inputs": {"width": 704, "height": 480, "length": 33, "batch_size": 1, "vae": ["3", 0]},
        "class_type": "Wan22ImageToVideoLatent",
        "_meta": {"title": "Video Latent"}
    },
    "7": {
        "inputs": {
            "seed": 0, "steps": 20, "cfg": 5.0,
            "sampler_name": "uni_pc", "scheduler": "simple", "denoise": 1.0,
            "model": ["1", 0], "positive": ["4", 0], "negative": ["5", 0], "latent_image": ["6", 0]
        },
        "class_type": "KSampler",
        "_meta": {"title": "KSampler"}
    },
    "8": {
        "inputs": {"samples": ["7", 0], "vae": ["3", 0]},
        "class_type": "VAEDecode",
        "_meta": {"title": "VAE Decode"}
    },
    "9": {
        "inputs": {"fps": 24, "images": ["8", 0]},
        "class_type": "CreateVideo",
        "_meta": {"title": "Create Video"}
    },
    "10": {
        "inputs": {"filename_prefix": "ComfyUI", "format": "auto", "codec": "auto", "video": ["9", 0]},
        "class_type": "SaveVideo",
        "_meta": {"title": "Save Video"}
    }
}

# Node mappings for video generation
wan22_nodes = [
    {"type": "model", "key": "unet_name", "node_ids": ["1"]},
    {"type": "prompt", "key": "text", "node_ids": ["4"]},
    {"type": "negative_prompt", "key": "text", "node_ids": ["5"]},
    {"type": "width", "key": "width", "node_ids": ["6"]},
    {"type": "height", "key": "height", "node_ids": ["6"]},
    {"type": "length", "key": "length", "node_ids": ["6"]},
    {"type": "seed", "key": "seed", "node_ids": ["7"]},
    {"type": "steps", "key": "steps", "node_ids": ["7"]}
]

# ============================================================================
# Configure Connections
# ============================================================================
current_time = int(time.time())

# Image generation connection
image_connection_id = str(uuid.uuid4())
image_connection = {
    "id": image_connection_id,
    "name": "ComfyUI FLUX-3",
    "type": "comfyui",
    "url": COMFYUI_URL,
    "key": COMFYUI_KEY,
    "config": {
        "enable": True,
        "capabilities": {"image_generation": True, "image_edit": False},
        "model_ids": ["FLUX-3-Image-Klein-Q8_0.gguf"],
        "access_grants": [{"principal_type": "user", "principal_id": "*", "permission": "read"}],
        "auth_type": "none",
        "headers": {},
        "size": "1024x1024",
        "steps": 20,
        "workflow": json.dumps(flux3_workflow),
        "nodes": flux3_nodes,
        "params": {}
    }
}

# Video generation connection
video_connection_id = str(uuid.uuid4())
video_connection = {
    "id": video_connection_id,
    "name": "ComfyUI Wan2.2",
    "type": "comfyui",
    "url": COMFYUI_URL,
    "key": COMFYUI_KEY,
    "config": {
        "enable": True,
        "model_ids": ["wan2.2_ti2v_5B_fp16.safetensors"],
        "access_grants": [{"principal_type": "user", "principal_id": "*", "permission": "read"}],
        "auth_type": "none",
        "headers": {},
        "size": "704x480",
        "seconds": 2,
        "fps": 24.0,
        "workflow": json.dumps(wan22_workflow),
        "nodes": wan22_nodes,
        "params": {}
    }
}

# Update database
updates = [
    ('images.connections', json.dumps([image_connection])),
    ('videos.connections', json.dumps([video_connection])),
    ('image_generation.enable', 'true'),
    ('video_generation.enable', 'true'),
    ('image_generation.default_model', f'"{image_connection_id}:FLUX-3-Image-Klein-Q8_0.gguf"'),
    ('video_generation.default_model', f'"{video_connection_id}:wan2.2_ti2v_5B_fp16.safetensors"')
]

with conn:
    for key, value in updates:
        cursor.execute('''
            INSERT INTO config(key, value, updated_at) 
            VALUES (?, ?, ?) 
            ON CONFLICT(key) DO UPDATE SET 
                value = excluded.value, 
                updated_at = excluded.updated_at
        ''', (key, value, current_time))

conn.close()

print("✓ WebUI media generation configured successfully")
print(f"  - Image generation: FLUX-3 via ComfyUI ({COMFYUI_URL})")
print(f"  - Video generation: Wan2.2 via ComfyUI ({COMFYUI_URL})")
print(f"  - Default image model: {image_connection_id}:FLUX-3-Image-Klein-Q8_0.gguf")
print(f"  - Default video model: {video_connection_id}:wan2.2_ti2v_5B_fp16.safetensors")
print(f"  - Previous configuration backed up to: {backup_file}")
