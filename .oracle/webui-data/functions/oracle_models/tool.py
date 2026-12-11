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
    return json.load(urllib.request.urlopen(req, timeout=600))["choices"][0]["message"]["content"]


async def specialist(task: str, text: str) -> str:
    import subprocess
    r = await asyncio.to_thread(subprocess.run,
        ["/home/jan/frankenstein/scripts/specialist-chat.sh", task, text],
        capture_output=True, text=True, timeout=2400)
    return r.stdout or r.stderr


import asyncio


class Tools:
    async def list_models(self) -> str:
        """List every model available on the Oracle server."""
        resp = await asyncio.to_thread(urllib.request.urlopen, "http://127.0.0.1:10110/v1/models", timeout=30)
        return ", ".join(m["id"] for m in json.load(resp)["data"])

    async def chat_model(self, model: str, prompt: str) -> str:
        """Send a prompt to any registered model (qwen4, inkling, minicpm5, nanbeige, gemma4, ...)."""
        return await chat(model, prompt)

    async def run_specialist(self, task: str, text: str) -> str:
        """Run a specialist: translate, research, tts, music or video."""
        return await specialist(task, text)