"""
title: Oracle Models
description: Chat with all Oracle models and run specialists (translate, research, tts, music, video).
version: 1.0.0
"""

import json
import urllib.request


async def chat(model: str, prompt: str) -> str:
    req = urllib.request.Request(
        "http://127.0.0.1:10110/v1/chat/completions",
        data=json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}], "max_tokens": 2048}).encode(),
        headers={"Content-Type": "application/json"})
    msg = json.load(urllib.request.urlopen(req, timeout=600))["choices"][0]["message"]
    return msg.get("content") or msg.get("reasoning_content", "")


async def specialist(task: str, text: str) -> str:
    import subprocess
    r = await asyncio.to_thread(subprocess.run,
        ["/home/jan/frankenstein/scripts/specialist-chat.sh", task, text],
        capture_output=True, text=True, timeout=2400)
    return r.stdout or r.stderr


import asyncio


class Tools:
    async def list_models(self) -> str:
        """List every model with what it is, does and where it runs."""
        resp = await asyncio.to_thread(urllib.request.urlopen, "http://127.0.0.1:10110/v1/models", timeout=30)
        names = ", ".join(m["id"] for m in json.load(resp)["data"])
        return (
            "qwen4: 35B MoE coding/reasoning LLM on GPU — main chat assistant. "
            "inkling: Mini-Unbound reasoning/vision LLM on GPU — reviews, image understanding. "
            "flash-next: Qwen Flash Next heavyweight reasoning on GPU. "
            "hy-mt2: 30B translation model on CPU. "
            "mirothinker: deep-research reasoning model on CPU. "
            "minicpm5/nanbeige/gemma4: smaller general LLMs on CPU. "
            "paddleocr: document OCR/extract on CPU. molmo3: geometry, depth, grounding on CPU. "
            "unlimited-svg: draws editable SVG images on CPU. Use generate_image tool for FLUX3 text-to-image (GPU) — not a chat model. Wan2.2 video, YuE2 music, OmniVoice TTS via run_specialist.\n" + names)

    async def chat_model(self, model: str, prompt: str) -> str:
        """Send a prompt to any registered model. Roles: qwen4/inkling reasoning; hy-mt2 translation; mirothinker deep research; minicpm5/nanbeige/gemma4 general CPU; unlimited-svg SVG drawing; molmo3 geometry; paddleocr OCR."""
        return await chat(model, prompt)

    async def generate_image(self, prompt: str) -> str:
        """Generate an image with the FLUX3 image model (not inkling)."""
        """Generate an image with FLUX3 and return its file path."""
        import subprocess
        out = "/app/backend/data/outputs/"
        import os; os.makedirs(out, exist_ok=True)
        path = out + "image.png"
        await asyncio.to_thread(subprocess.run, [
            "/host-oracle/runtimes/sdcpp/1f843098c1f25f432846aa7e4fc11011b53ff51c/sd-cli",
            "-m", "/host-oracle/models/flux3-klein-q8/FLUX-3-Image-Klein-Q8_0.gguf",
            "--llm", "/host-oracle/models/flux3-klein-q8/Qwen3-VL-4B-Instruct-Uncensored-AD-Q6_K.gguf",
            "--vae", "/host-oracle/models/flux3-klein-q8/ae.safetensors",
            "-p", prompt, "-o", path], capture_output=True, text=True, timeout=1200)
        return path

    async def songe(self, command: str) -> str:
        """Songe learning: sleep (train now), status or undo."""
        import subprocess, os
        env = dict(os.environ, HOME="/home/jan", PATH="/home/jan/.local/bin:/usr/bin:/bin")
        r = await asyncio.to_thread(subprocess.run, ["/home/jan/.local/bin/songe", command], capture_output=True, text=True, timeout=60, env=env)
        return r.stdout or r.stderr

    async def run_specialist(self, task: str, text: str) -> str:
        """Run a specialist: translate, research, tts, music or video."""
        return await specialist(task, text)