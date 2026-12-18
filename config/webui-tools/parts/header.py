"""
title: Oracle Models
description: Chat with all Oracle models and run specialists (translate, research, tts, stt transcription, dubbing, music, svg, image-to-video i2v animation).
version: 1.9.48
"""

import asyncio
import base64
import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request

ROUTER = 'http://127.0.0.1:10110/v1'
YUE_SERVER = 'http://127.0.0.1:8087'
COMFYUI = 'http://127.0.0.1:8188'
COMFY_CONTROL = 'http://127.0.0.1:8091'  # host-side kill/start bridge (oracle-comfy-control)
TTS_SERVER = 'http://127.0.0.1:8086'
F5_SERVER = 'http://127.0.0.1:8089'
CHATTERBOX_SERVER = 'http://127.0.0.1:8090'

# ABSOLUTE serial-render rule (owner directive 2026-12-15): the iGPU takes VRAM
# out of system RAM; one ComfyUI render at a time, and never start a video
# job unless there is real memory headroom. _comfy_submit() enforces both.
import threading as _threading
_comfy_gpu_lock = _threading.Lock()


