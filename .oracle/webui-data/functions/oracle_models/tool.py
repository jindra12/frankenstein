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

    async def songe(self, command: str) -> str:
        """Songe learning: sleep (train now), status or undo."""
        import subprocess, os
        env = dict(os.environ, HOME="/home/jan", PATH="/home/jan/.local/bin:/usr/bin:/bin")
        r = await asyncio.to_thread(subprocess.run, ["/home/jan/.local/bin/songe", command], capture_output=True, text=True, timeout=60, env=env)
        return r.stdout or r.stderr

    async def run_specialist(self, task: str, text: str) -> str:
        """Run a specialist: translate, research, tts, music or video."""
        return await specialist(task, text)