#!/usr/bin/env python3
"""Qwen-Image-Edit multi-reference combiner via ComfyUI.

Feed up to 3 images + an editing prompt -> ONE generated combination.
Runs Qwen-Image-Edit-2511 Q4_K_M GGUF with the lightx2v Lightning 8-step LoRA.
Successor to the kontext pipeline (comfy 0.48.0's flux-kontext path is broken).

Usage:
    oracle-edit.py --img A.png [B.jpg C.png] --prompt "..." [--out out.png]
                   [--steps N] [--cfg G] [--megapixels M] [--no-lora] [--seed S]
Images may be local paths or http(s) URLs. Prints the output path on success.
"""
import argparse
import io
import json
import mimetypes
import random
import time
import urllib.parse
import urllib.request
import uuid

COMFY = 'http://127.0.0.1:8188'
UNET = 'qwen-image-edit-2511-Q4_K_M.gguf'
LORA = 'qwen-image-edit-lightning-8steps.safetensors'
CLIP = 'qwen_2.5_vl_7b_fp8_scaled.safetensors'
VAE = 'qwen_image_vae.safetensors'


def _get(path):
    with urllib.request.urlopen(COMFY + path, timeout=15) as r:
        return json.load(r)


def _post_json(obj):
    req = urllib.request.Request(COMFY + '/prompt', data=json.dumps(obj).encode(),
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def _upload(name, data):
    boundary = uuid.uuid4().hex
    ctype = mimetypes.guess_type(name)[0] or 'image/png'
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="image"; '
            f'filename="{name}"\r\nContent-Type: {ctype}\r\n\r\n').encode() + data + \
        f'\r\n--{boundary}--\r\n'.encode()
    req = urllib.request.Request(COMFY + '/upload/image', data=body,
                                 headers={'Content-Type': f'multipart/form-data; boundary={boundary}'})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)['name']


def _fetch(src):
    if src.startswith(('http://', 'https://')):
        req = urllib.request.Request(src, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()
    with open(src, 'rb') as fh:
        return fh.read()


def edit(images, prompt, steps=8, cfg=1.0, megapixels=1.0, lora=True, seed=None):
    from PIL import Image

    names, sizes = [], []
    for i, src in enumerate(images[:3]):
        raw = _fetch(src)
        im = Image.open(io.BytesIO(raw))
        ext = (urllib.parse.urlparse(src).path.rsplit('.', 1)[-1].lower()
               if src.startswith('http') else src.rsplit('.', 1)[-1].lower())
        names.append(_upload(f'edit-ref-{i}.{ext or "png"}', raw))
        sizes.append(im.size)

    # Output canvas follows the first image's aspect, capped at ~megapixels, /16
    w, h = sizes[0]
    scale = min(1.0, (megapixels * 1e6 / (w * h)) ** 0.5)
    ow, oh = int(w * scale) // 16 * 16, int(h * scale) // 16 * 16

    wf = {
        '1': {'class_type': 'UnetLoaderGGUF', 'inputs': {'unet_name': UNET}},
        '2': {'class_type': 'CLIPLoader',
              'inputs': {'clip_name': CLIP, 'type': 'qwen_image'}},
        '3': {'class_type': 'VAELoader', 'inputs': {'vae_name': VAE}},
        '5': {'class_type': 'LoraLoaderModelOnly',
              'inputs': {'model': ['1', 0], 'lora_name': LORA, 'strength_model': 1.0}},
    }
    refs = {}
    for i, nm in enumerate(names):
        nid = 10 + i
        wf[str(nid)] = {'class_type': 'LoadImage', 'inputs': {'image': nm}}
        refs[f'image{i + 1}'] = [str(nid), 0]
    enc = {'class_type': 'TextEncodeQwenImageEditPlus',
           'inputs': {'clip': ['2', 0], 'prompt': prompt, 'vae': ['3', 0], **refs}}
    wf['20'] = enc
    wf['21'] = {'class_type': 'TextEncodeQwenImageEditPlus',
                'inputs': {'clip': ['2', 0], 'prompt': '', 'vae': ['3', 0],
                           **{k: v for k, v in refs.items()}}}
    wf['22'] = {'class_type': 'EmptySD3LatentImage', 'inputs': {'width': ow, 'height': oh, 'batch_size': 1}}
    model_link = ['5', 0] if lora else ['1', 0]
    wf['30'] = {'class_type': 'KSampler', 'inputs': {
        'model': model_link, 'positive': ['20', 0], 'negative': ['21', 0], 'latent_image': ['22', 0],
        'seed': seed if seed is not None else random.randint(1, 2**31), 'steps': steps,
        'cfg': cfg, 'sampler_name': 'euler', 'scheduler': 'simple', 'denoise': 1.0}}
    wf['31'] = {'class_type': 'VAEDecode', 'inputs': {'samples': ['30', 0], 'vae': ['3', 0]}}
    prefix = f'oracle-edit-{uuid.uuid4().hex[:8]}'
    wf['32'] = {'class_type': 'SaveImage', 'inputs': {'filename_prefix': prefix, 'images': ['31', 0]}}
    return _post_json({'prompt': wf}), prefix


def _wait(prompt_id, timeout=2400):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            h = _get(f'/history/{prompt_id}')
            if h:
                entry = h[prompt_id]
                status = entry.get('status', {})
                if status.get('completed'):
                    for out in entry.get('outputs', {}).values():
                        for img in out.get('images', []):
                            url = (f'{COMFY}/view?filename={urllib.parse.quote(img["filename"])}'
                                   f'&subfolder={urllib.parse.quote(img.get("subfolder", ""))}'
                                   f'&type={img.get("type", "output")}')
                            with urllib.request.urlopen(url, timeout=60) as r:
                                return r.read()
                if status.get('status_str') == 'error':
                    raise RuntimeError(f'comfy error: {json.dumps(status)[:400]}')
        except RuntimeError:
            raise
        except Exception:
            pass
        time.sleep(4)
    raise TimeoutError('qwen edit render timed out')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--img', action='append', required=True)
    ap.add_argument('--prompt', required=True)
    ap.add_argument('--out', default='')
    ap.add_argument('--steps', type=int, default=8)
    ap.add_argument('--cfg', type=float, default=1.0)
    ap.add_argument('--megapixels', type=float, default=1.0)
    ap.add_argument('--no-lora', action='store_true')
    ap.add_argument('--seed', type=int, default=None)
    args = ap.parse_args()
    if not _get('/system_stats'):
        raise SystemExit('ComfyUI is down; start it first (scripts/comfyui-start.sh)')
    pid, prefix = edit(args.img, args.prompt, steps=args.steps, cfg=args.cfg,
                       megapixels=args.megapixels, lora=not args.no_lora, seed=args.seed)
    data = _wait(pid)
    out = args.out or f'/home/jan/downloads/edit-{prefix}.png'
    with open(out, 'wb') as fh:
        fh.write(data)
    print(out)


if __name__ == '__main__':
    main()
