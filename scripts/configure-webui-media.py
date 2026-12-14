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
# VIDEO GENERATION: Wan2.2 A14B dual-expert distill (single connection)
# ============================================================================
wan_a14b_workflow = {
    "1": {"inputs": {"unet_name": "Wan2.2-T2V-A14B-HighNoise-Q4_K_M.gguf", "weight_dtype": "default"},
          "class_type": "UnetLoaderGGUF", "_meta": {"title": "Load A14B High Noise"}},
    "2": {"inputs": {"lora_name": "wan2.2_t2v_A14b_high_lightx2v_4step.safetensors", "strength_model": 1.0, "model": ["1", 0]},
          "class_type": "LoraLoaderModelOnly", "_meta": {"title": "LightX2V High LoRA"}},
    "3": {"inputs": {"shift": 5.0, "model": ["2", 0]},
          "class_type": "ModelSamplingSD3", "_meta": {"title": "Sigma Shift High"}},
    "4": {"inputs": {"unet_name": "Wan2.2-T2V-A14B-LowNoise-Q4_K_M.gguf", "weight_dtype": "default"},
          "class_type": "UnetLoaderGGUF", "_meta": {"title": "Load A14B Low Noise"}},
    "5": {"inputs": {"lora_name": "wan2.2_t2v_A14b_low_lightx2v_4step.safetensors", "strength_model": 1.0, "model": ["4", 0]},
          "class_type": "LoraLoaderModelOnly", "_meta": {"title": "LightX2V Low LoRA"}},
    "6": {"inputs": {"shift": 5.0, "model": ["5", 0]},
          "class_type": "ModelSamplingSD3", "_meta": {"title": "Sigma Shift Low"}},
    "7": {"inputs": {"clip_name": "umt5-xxl-wan.gguf", "type": "wan"},
          "class_type": "CLIPLoaderGGUF", "_meta": {"title": "Load Text Encoder"}},
    "8": {"inputs": {"vae_name": "wan_2.1_vae.safetensors"},
          "class_type": "VAELoader", "_meta": {"title": "Load VAE"}},
    "9": {"inputs": {"text": "", "clip": ["7", 0]},
          "class_type": "CLIPTextEncode", "_meta": {"title": "Positive Prompt"}},
    "10": {"inputs": {"text": "blurry, low quality, distorted, ugly, static, frozen", "clip": ["7", 0]},
           "class_type": "CLIPTextEncode", "_meta": {"title": "Negative Prompt"}},
    "11": {"inputs": {"width": 704, "height": 480, "length": 49, "batch_size": 1},
           "class_type": "EmptyHunyuanLatentVideo", "_meta": {"title": "Video Latent"}},
    "12": {"inputs": {"seed": 0, "steps": 4, "cfg": 1.0, "sampler_name": "uni_pc", "scheduler": "simple",
                      "denoise": 1.0, "model": ["3", 0], "positive": ["9", 0], "negative": ["10", 0],
                      "latent_image": ["11", 0], "add_noise": "enable", "noise_seed": 0,
                      "start_at_step": 0, "end_at_step": 2, "return_with_leftover_noise": "enable"},
           "class_type": "KSamplerAdvanced", "_meta": {"title": "High Noise Sampler"}},
    "13": {"inputs": {"seed": 0, "steps": 4, "cfg": 1.0, "sampler_name": "uni_pc", "scheduler": "simple",
                      "denoise": 1.0, "model": ["6", 0], "positive": ["9", 0], "negative": ["10", 0],
                      # Chain from the High Noise Sampler output (official ComfyUI
                      # Wan2.2 14B T2V pattern); sampling from the empty latent
                      # discards the high pass and yields a flat dark blob.
                      "latent_image": ["12", 0], "add_noise": "disable", "noise_seed": 0,
                      "start_at_step": 2, "end_at_step": 4, "return_with_leftover_noise": "disable"},
           "class_type": "KSamplerAdvanced", "_meta": {"title": "Low Noise Sampler"}},
    "14": {"inputs": {"samples": ["13", 0], "vae": ["8", 0]},
           "class_type": "VAEDecode", "_meta": {"title": "VAE Decode"}},
    "15": {"inputs": {"fps": 24, "images": ["14", 0]},
           "class_type": "CreateVideo", "_meta": {"title": "Create Video"}},
    "16": {"inputs": {"filename_prefix": "wan-a14b", "format": "auto", "codec": "auto", "video": ["15", 0]},
           "class_type": "SaveVideo", "_meta": {"title": "Save Video"}}
}

wan_a14b_nodes = [
    {"type": "model", "key": "unet_name", "node_ids": ["1"]},
    {"type": "prompt", "key": "text", "node_ids": ["9"]},
    {"type": "negative_prompt", "key": "text", "node_ids": ["10"]},
    {"type": "width", "key": "width", "node_ids": ["11"]},
    {"type": "height", "key": "height", "node_ids": ["11"]},
    {"type": "length", "key": "length", "node_ids": ["11"]},
    {"type": "seed", "key": "noise_seed", "node_ids": ["12", "13"]}
]

# ============================================================================
# VIDEO GENERATION: Wan2.2 A14B + BiRefNet matte -> transparent webm (vp9)
# Same dual-expert sampling as above; instead of SaveVideo(mp4), the decoded
# frames go through background removal and are encoded with a real alpha
# channel. ComfyUI mask convention is white=transparent, so the BiRefNet
# foreground mask is inverted before JoinImageWithAlpha (same chain as the
# official "Remove Background (BiRefNet)" blueprint).
# ============================================================================
wan_a14b_alpha_workflow = {k: v for k, v in wan_a14b_workflow.items() if k not in ("15", "16")}
wan_a14b_alpha_workflow.update({
    "17": {"inputs": {"bg_removal_name": "birefnet_v2_cod_bf16.safetensors"},
           "class_type": "LoadBackgroundRemovalModel", "_meta": {"title": "Load BiRefNet v2"}},
    "18": {"inputs": {"bg_removal_model": ["17", 0], "image": ["14", 0]},
           "class_type": "RemoveBackground", "_meta": {"title": "Matte Foreground"}},
    "19": {"inputs": {"mask": ["18", 0]},
           "class_type": "InvertMask", "_meta": {"title": "Invert To Alpha"}},
    "20": {"inputs": {"image": ["14", 0], "alpha": ["19", 0]},
           "class_type": "JoinImageWithAlpha", "_meta": {"title": "RGBA Frames"}},
    "21": {"inputs": {"images": ["20", 0], "codec": "vp9", "fps": 24.0, "crf": 30.0,
                      "filename_prefix": "wan-a14b-alpha"},
           "class_type": "SaveWEBM", "_meta": {"title": "Save Transparent WebM"}}
})

wan_a14b_alpha_nodes = wan_a14b_nodes

# Node mappings for video generation
# ============================================================================
# Configure Connections (idempotent: merge by name, reuse existing ids)
# ============================================================================
current_time = int(time.time())

existing_images, existing_videos = [], []
for key in ('images.connections', 'videos.connections'):
    row = cursor.execute('SELECT value FROM config WHERE key=?', (key,)).fetchone()
    conns = json.loads(row[0]) if row and row[0] else []
    if key == 'images.connections':
        existing_images = conns
    else:
        existing_videos = conns


def upsert(connections, name, factory):
    for c in connections:
        if c.get('name') == name:
            c.update(factory(c['id']))
            return c
    conn = factory(str(uuid.uuid4()))
    connections.append(conn)
    return conn


image_connection = upsert(existing_images, 'ComfyUI FLUX-3', lambda cid: {
    "id": cid,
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
    }})

# Single recommended video connection (owner directive 2026-12-13): drop the
# legacy TI2V-5B duplicate so console and chat resolve one identical config.
existing_videos = [c for c in existing_videos if c.get('name') != 'ComfyUI Wan2.2']

wan_a14b_connection = upsert(existing_videos, 'wan-a14b-distill', lambda cid: {
    "id": cid,
    "name": "wan-a14b-distill",
    "type": "comfyui",
    "url": COMFYUI_URL,
    "key": COMFYUI_KEY,
    "config": {
        "enable": True,
        "model_ids": ["Wan2.2-T2V-A14B-HighNoise-Q4_K_M.gguf"],
        "access_grants": [{"principal_type": "user", "principal_id": "*", "permission": "read"}],
        "auth_type": "none",
        "headers": {},
        "size": "704x480",
        "seconds": 2,
        "fps": 24.0,
        "workflow": json.dumps(wan_a14b_workflow),
        "nodes": wan_a14b_nodes,
        "params": {}
    }})

wan_a14b_alpha_connection = upsert(existing_videos, 'wan-a14b-alpha', lambda cid: {
    "id": cid,
    "name": "wan-a14b-alpha",
    "type": "comfyui",
    "url": COMFYUI_URL,
    "key": COMFYUI_KEY,
    "config": {
        "enable": True,
        "model_ids": ["Wan2.2-T2V-A14B-HighNoise-Q4_K_M.gguf"],
        "access_grants": [{"principal_type": "user", "principal_id": "*", "permission": "read"}],
        "auth_type": "none",
        "headers": {},
        "size": "704x480",
        "seconds": 2,
        "fps": 24.0,
        "workflow": json.dumps(wan_a14b_alpha_workflow),
        "nodes": wan_a14b_alpha_nodes,
        "params": {}
    }})

# Update database
updates = [
    ('images.connections', json.dumps(existing_images)),
    ('videos.connections', json.dumps(existing_videos)),
    ('image_generation.enable', 'true'),
    ('video_generation.enable', 'true'),
    ('image_generation.default_model', f'"{image_connection["id"]}:FLUX-3-Image-Klein-Q8_0.gguf"'),
    ('video_generation.default_model', f'"{wan_a14b_connection["id"]}:Wan2.2-T2V-A14B-HighNoise-Q4_K_M.gguf"')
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
print(f"  - Video generation (default): wan-a14b-distill (A14B dual-expert + LightX2V)")
print(f"  - Video generation (alpha): wan-a14b-alpha (A14B + BiRefNet matte -> transparent webm/vp9)")
print(f"  - Default image model: {image_connection['id']}:FLUX-3-Image-Klein-Q8_0.gguf")
print(f"  - Default video model: {wan_a14b_connection['id']}:Wan2.2-T2V-A14B-HighNoise-Q4_K_M.gguf")
print(f"  - Previous configuration backed up to: {backup_file}")
