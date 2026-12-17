#!/usr/bin/env python3
"""FLUX Kontext multi-reference combiner — diffusers backend (torch runtime).

Feed reference image(s) + an editing prompt -> ONE composited image.
Runs FLUX.1-Kontext-dev Lightning (camenduru merge, native diffusers shards)
directly through FluxKontextPipeline; bypasses ComfyUI because its 0.48.0 pin
has a broken kontext path (even the official example workflow fails there).

Usage:
    oracle-kontext.py --img A.png [B.jpg ...] --prompt "..." [--out out.png]
                      [--steps N] [--guidance G] [--megapixels M] [--seed S]
Images may be local paths or http(s) URLs. Prints the output path on success.
"""
import argparse
import io
import time
import urllib.request

MODEL_DIR = '/home/jan/downloads/kontext-build/diffusers-model'


def _fetch_bytes(src):
    if src.startswith(('http://', 'https://')):
        req = urllib.request.Request(src, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()
    with open(src, 'rb') as fh:
        return fh.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--img', action='append', required=True)
    ap.add_argument('--prompt', required=True)
    ap.add_argument('--out', default='')
    ap.add_argument('--steps', type=int, default=8)
    ap.add_argument('--guidance', type=float, default=2.5)
    ap.add_argument('--megapixels', type=float, default=0.24)
    ap.add_argument('--seed', type=int, default=None)
    args = ap.parse_args()

    import torch
    from PIL import Image
    from diffusers import FluxKontextPipeline

    t0 = time.time()
    pipe = FluxKontextPipeline.from_pretrained(MODEL_DIR, torch_dtype=torch.bfloat16)
    # shared iGPU with a tight GTT pool
    pipe.to('cuda')
    print(f'[kontext] loaded in {time.time() - t0:.0f}s', flush=True)

    max_px = int(args.megapixels * 1_000_000)
    refs = []
    for src in args.img[:4]:
        img = Image.open(io.BytesIO(_fetch_bytes(src))).convert('RGB')
        w, h = img.size
        if w * h > max_px:
            scale = (max_px / (w * h)) ** 0.5
            img = img.resize((int(w * scale) // 16 * 16, int(h * scale) // 16 * 16), Image.LANCZOS)
        refs.append(img)

    # this diffusers kontext pipeline takes ONE reference tensor; stitch multiples
    # side by side (uniform height) so kontext sees them on one canvas
    if len(refs) > 1:
        h = min(im.height for im in refs)
        refs = [im.resize((int(im.width * h / im.height), h), Image.LANCZOS) for im in refs]
        canvas = Image.new('RGB', (sum(im.width for im in refs), h), 'white')
        x = 0
        for im in refs:
            canvas.paste(im, (x, 0))
            x += im.width
        refs = [canvas]

    gen = torch.Generator(device='cuda').manual_seed(args.seed) if args.seed is not None else None
    image = pipe(prompt=args.prompt, image=refs[0],
                 num_inference_steps=args.steps, guidance_scale=args.guidance,
                 generator=gen).images[0]

    out = args.out or f'/home/jan/downloads/kontext-{int(time.time())}.png'
    image.save(out)
    print(f'[kontext] done in {time.time() - t0:.0f}s total')
    print(out)


if __name__ == '__main__':
    main()
