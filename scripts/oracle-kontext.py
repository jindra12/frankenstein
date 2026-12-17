#!/usr/bin/env python3
"""FLUX Kontext multi-reference combiner (host side, stdlib only).

Feed two (or more) reference images + a prompt -> one generated combination.
Usage:
    oracle-kontext.py --img A.png [B.jpg ...] --prompt "..." [--out out.png] [--steps N]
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
UNET = 'flux1-kontext-dev-Q4_K_M.gguf'
T5 = 't5xxl_fp8_e4m3fn_scaled.safetensors'


def _get(path):
    with urllib.request.urlopen(COMFY + path, timeout=15) as r:
        return json.load(r)


def _post_json(path, obj, timeout=60):
    req = urllib.request.Request(COMFY + path, data=json.dumps(obj).encode(),
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _upload_image(name, data):
    """Multipart upload to ComfyUI /upload/image; returns the stored filename."""
    boundary = uuid.uuid4().hex
    ctype = mimetypes.guess_type(name)[0] or 'image/png'
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="image"; '
            f'filename="{name}"\r\nContent-Type: {ctype}\r\n\r\n').encode() + data + \
        f'\r\n--{boundary}--\r\n'.encode()
    req = urllib.request.Request(COMFY + '/upload/image', data=body,
                                 headers={'Content-Type': f'multipart/form-data; boundary={boundary}'})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)['name']


def _fetch_bytes(src):
    if src.startswith(('http://', 'https://')):
        with urllib.request.urlopen(urllib.request.Request(src, headers={'User-Agent': 'Mozilla/5.0'}),
                                    timeout=60) as r:
            return r.read()
    with open(src, 'rb') as fh:
        return fh.read()


def combine(images, prompt, steps=8, megapixels=0.35, cache=True, unet=UNET, seed=None):
    names = []
    for i, src in enumerate(images[:3]):
        raw = _fetch_bytes(src)
        ext = urllib.parse.urlparse(src).path.rsplit('.', 1)[-1].lower() if src.startswith('http') else src.rsplit('.', 1)[-1].lower()
        names.append(_upload_image(f'kontext-ref-{i}.{ext or "png"}', raw))

    # Chain references: first image seeds the latent chain, later ones stack via ReferenceLatent.
    # Proven kontext-GGUF graph: stitch refs -> scale -> encode; the encoded
    # reference IS the sampler latent (denoise 1.0); positive goes through
    # ReferenceLatent + FluxGuidance, negative is zeroed conditioning.
    wf = {
        '1': {'class_type': 'UnetLoaderGGUF', 'inputs': {'unet_name': unet}},
        '2': {'class_type': 'DualCLIPLoader',
              'inputs': {'clip_name1': 'clip_l.safetensors', 'clip_name2': T5, 'type': 'flux'}},
        '3': {'class_type': 'VAELoader', 'inputs': {'vae_name': 'ae.safetensors'}},
        '6': {'class_type': 'CLIPTextEncode', 'inputs': {'text': prompt, 'clip': ['2', 0]}},
    }
    wf['20'] = {'class_type': 'LoadImage', 'inputs': {'image': names[0]}}
    acc = ['20', 0]
    for i, nm in enumerate(names[1:], start=1):
        nid = 30 + i * 3
        wf[str(nid)] = {'class_type': 'LoadImage', 'inputs': {'image': nm}}
        wf[str(nid + 1)] = {'class_type': 'ImageStitch',
                            'inputs': {'image1': acc, 'image2': [str(nid), 0],
                                       'direction': 'right', 'match_image_size': True, 'spacing_width': 0, 'spacing_color': 'white'}}
        acc = [str(nid + 1), 0]
    wf['50'] = {'class_type': 'FluxKontextImageScale', 'inputs': {'image': acc}}
    wf['51'] = {'class_type': 'ReferenceMultiLatent', 'inputs': {
        'positive': ['6', 0], 'negative': ['6', 0], 'vae': ['3', 0],
        'resolution': {'resolution': 'resize', 'megapixels': megapixels}, 'image0': ['50', 0]}}
    wf['53'] = {'class_type': 'FluxGuidance', 'inputs': {'conditioning': ['51', 0], 'guidance': 2.5}}
    wf['54'] = {'class_type': 'ConditioningZeroOut', 'inputs': {'conditioning': ['51', 1]}}
    if cache:
        wf['55'] = {'class_type': 'EasyCache', 'inputs': {
            'model': ['1', 0], 'reuse_threshold': 0.15, 'start_percent': 0.1, 'end_percent': 1.0, 'verbose': False}}
        model_link = ['55', 0]
    else:
        model_link = ['1', 0]
    wf['10'] = {'class_type': 'KSampler', 'inputs': {
        'model': model_link, 'positive': ['53', 0], 'negative': ['54', 0], 'latent_image': ['51', 2],
        'seed': seed if seed is not None else random.randint(1, 2**31), 'steps': steps,
        'cfg': 1.0, 'sampler_name': 'euler', 'scheduler': 'beta', 'denoise': 1.0}}
    wf['12'] = {'class_type': 'VAEDecode', 'inputs': {'samples': ['10', 0], 'vae': ['3', 0]}}
    fname = f'oracle-kontext-{uuid.uuid4().hex[:8]}'
    wf['13'] = {'class_type': 'SaveImage', 'inputs': {'filename_prefix': fname, 'images': ['12', 0]}}
    return _post_json('/prompt', {'prompt': wf}), fname


def _wait(prompt_id, timeout=1800):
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
        time.sleep(3)
    raise TimeoutError('kontext render timed out')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--img', action='append', required=True)
    ap.add_argument('--prompt', required=True)
    ap.add_argument('--out', default='')
    ap.add_argument('--steps', type=int, default=8)
    ap.add_argument('--megapixels', type=float, default=0.35)
    ap.add_argument('--no-cache', action='store_true')
    ap.add_argument('--unet', default='flux-kontext-lightning-Q4_K_M.gguf')
    args = ap.parse_args()
    if not _get('/system_stats'):
        raise SystemExit('ComfyUI is down; start it first (scripts/comfyui-start.sh)')
    pid, prefix = combine(args.img, args.prompt, steps=args.steps, megapixels=args.megapixels, cache=not args.no_cache, unet=args.unet)
    data = _wait(pid)
    out = args.out or f'/home/jan/downloads/kontext-{prefix}.png'
    with open(out, 'wb') as fh:
        fh.write(data)
    print(out)


if __name__ == '__main__':
    main()