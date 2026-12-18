# GENERATED FILE - DO NOT EDIT.
# Built by scripts/build-webui-tool.py from config/webui-tools/parts/*.py
# (ordered by the PART ORDER list in that script). Edit the parts and rebuild:
#   python3 scripts/build-webui-tool.py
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


def _mem_available_gb() -> float:
    """MemAvailable from /proc/meminfo in GB."""
    try:
        with open('/proc/meminfo') as fh:
            for line in fh:
                if line.startswith('MemAvailable:'):
                    return int(line.split()[1]) / 1048576
    except OSError:
        pass
    return 99.0


def _queue_busy() -> bool:
    try:
        with urllib.request.urlopen(COMFYUI + '/queue', timeout=10) as resp:
            q = json.load(resp)
        return bool(q.get('queue_running')) or bool(q.get('queue_pending'))
    except Exception:
        return True  # unreachable ComfyUI = treat as busy, fail safe


def _comfy_alive() -> bool:
    try:
        with urllib.request.urlopen(COMFYUI + '/system_stats', timeout=3):
            return True
    except Exception:
        return False


def _ensure_comfy_running():
    """If-dead-then-start: when ComfyUI was killed via comfyui_power (or crashed),
    ask the host control bridge to bring it back before rendering."""
    if _comfy_alive():
        return
    req = urllib.request.Request(COMFY_CONTROL + '/start', data=b'', method='POST')
    with urllib.request.urlopen(req, timeout=1500) as r:
        r.read()
    deadline = time.time() + 600
    while time.time() < deadline and not _comfy_alive():
        time.sleep(5)
    if not _comfy_alive():
        raise RuntimeError('ComfyUI control bridge could not bring the server up')


def _comfy_wait_for_slot(min_mem_gb: float = 20.0, max_wait_s: float = 3600.0):
    """Block until this box can take exactly ONE render: the lock is held by
    no other oracle render, ComfyUI's queue is empty, and enough RAM is free.
    The iGPU carves VRAM from system RAM, so overloading crashes the serving
    stack — never bypass this."""
    _comfy_gpu_lock.acquire()
    deadline = time.time() + max_wait_s
    started = False
    while time.time() < deadline:
        if not _comfy_alive():
            # Server is down (killed/crashed): bring it back once, then keep waiting.
            if not started:
                started = True
                try:
                    _ensure_comfy_running()
                except Exception as exc:
                    print('comfy auto-start failed:', exc, flush=True)
            time.sleep(15)
            continue
        if not _queue_busy() and _mem_available_gb() >= min_mem_gb:
            return
        time.sleep(15)


class _ComfySlot:
    """Context manager pairing _comfy_wait_for_slot with lock release."""

    def __enter__(self):
        _comfy_wait_for_slot()
        return self

    def __exit__(self, *exc):
        _comfy_gpu_lock.release()
        return False

# FLUX-3 raster workflow (same nodes as the WebUI ComfyUI image connection).
FLUX_WORKFLOW = {
    '1': {'inputs': {'unet_name': 'FLUX-3-Image-Klein-Q8_0.gguf'}, 'class_type': 'UnetLoaderGGUF'},
    '2': {'inputs': {'clip_name': 'qwen3vl_4b_int8_convrot.safetensors', 'type': 'flux3'}, 'class_type': 'CLIPLoader'},
    '3': {'inputs': {'vae_name': 'ae.safetensors'}, 'class_type': 'VAELoader'},
    '4': {'inputs': {'text': '', 'clip': ['2', 0]}, 'class_type': 'CLIPTextEncode'},
    '5': {'inputs': {'text': '', 'clip': ['2', 0]}, 'class_type': 'CLIPTextEncode'},
    '6': {'inputs': {'width': 512, 'height': 512, 'batch_size': 1}, 'class_type': 'EmptyFlux2LatentImage'},
    '7': {'inputs': {'sampler_name': 'euler'}, 'class_type': 'KSamplerSelect'},
    '8': {'inputs': {'steps': 20, 'width': 512, 'height': 512}, 'class_type': 'Flux2Scheduler'},
    '9': {'inputs': {'cfg': 5.0, 'model': ['1', 0], 'positive': ['4', 0], 'negative': ['5', 0]}, 'class_type': 'CFGGuider'},
    '10': {'inputs': {'noise': ['11', 0], 'guider': ['9', 0], 'sampler': ['7', 0], 'sigmas': ['8', 0], 'latent_image': ['6', 0]}, 'class_type': 'SamplerCustomAdvanced'},
    '11': {'inputs': {'noise_seed': 0}, 'class_type': 'RandomNoise'},
    '12': {'inputs': {'samples': ['10', 0], 'vae': ['3', 0]}, 'class_type': 'VAEDecode'},
    '13': {'inputs': {'filename_prefix': 'oracle-svg-src', 'images': ['12', 0]}, 'class_type': 'SaveImage'},
}


def _flux_raster(prompt: str) -> bytes:
    """Render a small raster through ComfyUI and return PNG bytes. Hard-fails if the render is empty or degenerate."""
    with _ComfySlot():
        return _flux_raster_inner(prompt)


def _flux_raster_inner(prompt: str) -> bytes:
    import copy
    import time as _time
    import urllib.parse
    workflow = copy.deepcopy(FLUX_WORKFLOW)
    workflow['4']['inputs']['text'] = prompt + ', simple flat vector illustration, clean shapes'
    req = urllib.request.Request(COMFYUI + '/prompt',
                                 data=json.dumps({'prompt': workflow}).encode(),
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=60) as resp:
        prompt_id = json.load(resp)['prompt_id']
    for _ in range(240):
        _time.sleep(5)
        with urllib.request.urlopen(f'{COMFYUI}/history/{prompt_id}', timeout=30) as resp:
            history = json.load(resp)
        if prompt_id in history:
            outputs = history[prompt_id].get('outputs', {})
            for node_out in outputs.values():
                for img in node_out.get('images', []):
                    qs = urllib.parse.urlencode({'filename': img['filename'],
                                                  'subfolder': img.get('subfolder', ''),
                                                  'type': img.get('type', 'output')})
                    with urllib.request.urlopen(f'{COMFYUI}/view?{qs}', timeout=60) as r2:
                        return r2.read()
            raise RuntimeError('ComfyUI finished without image output')
    raise TimeoutError('ComfyUI render timed out')


def _svg_from_image(prompt: str, png: bytes) -> str:
    b64 = base64.b64encode(png).decode()
    payload = {'model': 'unlimited-svg', 'max_tokens': 8192, 'messages': [{'role': 'user', 'content': [
        {'type': 'image_url', 'image_url': {'url': f'data:image/png;base64,{b64}'}},
        {'type': 'text', 'text': ' SVG:'},
    ]}]}
    req = urllib.request.Request(ROUTER + '/chat/completions', data=json.dumps(payload).encode(),
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=1800) as resp:
        msg = json.load(resp)['choices'][0]['message']
    out = msg.get('content') or msg.get('reasoning_content', '')
    match = re.search(r'<svg[\s\S]*?</svg>', out)
    if not match:
        raise RuntimeError('unlimited-svg returned no <svg> markup: ' + out[:200])
    return match.group(0)


def _chat_sync(model: str, prompt: str) -> str:
    req = urllib.request.Request(
        ROUTER + '/chat/completions',
        data=json.dumps({'model': model, 'messages': [{'role': 'user', 'content': prompt}], 'max_tokens': 8192}).encode(),
        headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=1800) as resp:
            msg = json.load(resp)['choices'][0]['message']
    except urllib.error.HTTPError as exc:
        body = exc.read().decode(errors='replace')[:200]
        return (f'Router error {exc.code} for model "{model}": {body}. '
                'Valid ids: chonk, qwen4, inkling, flash-next, hy-mt2, mirothinker, minicpm5, nanbeige, gemma4, paddleocr, molmo3, unlimited-svg.')
    return msg.get('content') or msg.get('reasoning_content', '')


async def chat(model: str, prompt: str) -> str:
    return await asyncio.to_thread(_chat_sync, model, prompt)


def _run(cmd: list[str], env_extra: dict[str, str] | None = None, timeout: int = 1800) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env.update(env_extra or {})
    return subprocess.run(cmd, capture_output=True, text=False, timeout=timeout, env=env)


async def attach_audio(request, user_model, chat_id, message_id, emitter, audio_bytes: bytes, content_type: str, filename_ext: str):
    """Register generated audio as a WebUI file and attach it to the current chat message."""
    import io
    from fastapi import UploadFile
    from open_webui.utils.files import upload_file_handler
    from open_webui.models.chats import Chats
    from open_webui.utils.chat_id import is_saved_chat_id

    filename = f'oracle-audio{filename_ext}'
    metadata = {'chat_id': chat_id, 'message_id': message_id} if chat_id and message_id else {}
    upload = UploadFile(file=io.BytesIO(audio_bytes), filename=filename,
                        headers={'content-type': content_type})
    file_item = await upload_file_handler(request, file=upload, metadata=metadata, process=False, user=user_model)
    url = request.app.url_path_for('get_file_content_by_id', id=file_item.id)
    files = [{'type': 'audio', 'url': url, 'name': filename}]
    if is_saved_chat_id(chat_id) and message_id:
        db_files = await Chats.add_message_files_by_id_and_message_id(chat_id, message_id, files)
        if db_files is not None:
            files = db_files
    if emitter and files:
        await emitter({'type': 'chat:message:files', 'data': {'files': files}})
    return url


def _inline_media(tag: str, url: str) -> str:
    """Return a markdown playback/download link for the model to include verbatim in its reply."""
    label = {'audio': '▶ Play / download audio', 'video': '▶ Play / download video',
             'file': '📊 Open interactive chart'}[tag]
    return f'Include exactly this markdown link verbatim in your reply:\n[{label}]({url})'


async def _resolve_upload_path(ref: str) -> str:
    """Resolve a chat file reference (WebUI file URL or bare id) to its stored path in the container."""
    from open_webui.models.files import Files

    m = re.search(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', ref or '')
    if not m:
        raise ValueError(f'not a WebUI file reference: {ref}')
    fm = await Files.get_file_by_id(m.group(0))
    if not fm:
        raise ValueError(f'file not found: {m.group(0)}')
    for candidate in (fm.path, f'{fm.path}_{fm.filename}',
                      os.path.join(os.path.dirname(fm.path), fm.filename)):
        if os.path.exists(candidate):
            return candidate
    raise FileNotFoundError(f'stored file missing for {fm.id} ({fm.path})')


async def _attach_video(request, user_model, chat_id, message_id, emitter, video_bytes: bytes, filename: str):
    """Register a generated video as a WebUI file and attach it to the current chat message."""
    import io
    from fastapi import UploadFile
    from open_webui.utils.files import upload_file_handler
    from open_webui.models.chats import Chats
    from open_webui.utils.chat_id import is_saved_chat_id

    metadata = {'chat_id': chat_id, 'message_id': message_id} if chat_id and message_id else {}
    upload = UploadFile(file=io.BytesIO(video_bytes), filename=filename,
                        headers={'content-type': 'video/mp4'})
    file_item = await upload_file_handler(request, file=upload, metadata=metadata, process=False, user=user_model)
    url = request.app.url_path_for('get_file_content_by_id', id=file_item.id)
    files = [{'type': 'video', 'url': url, 'name': filename}]
    if is_saved_chat_id(chat_id) and message_id:
        db_files = await Chats.add_message_files_by_id_and_message_id(chat_id, message_id, files)
        if db_files is not None:
            files = db_files
    if emitter and files:
        await emitter({'type': 'chat:message:files', 'data': {'files': files}})
    return url


def _sniff_ext(data: bytes) -> str:
    if data[:4] == b'RIFF':
        return '.wav'
    if data[:3] == b'ID3' or (data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return '.mp3'
    if data[:4] == b'OggS':
        return '.ogg'
    if data[4:8] == b'ftyp':
        return '.mp4'
    if data[:2] == b'\x1a\x45':
        return '.webm'
    return '.bin'


def _recent_uploads_audio(max_age_hours: float = 12.0) -> str | None:
    """Path of the most recently uploaded audio file in this WebUI instance, or None."""
    import glob as _glob
    candidates = []
    try:
        from open_webui.config import DATA_DIR
        candidates.append(os.path.join(str(DATA_DIR), 'uploads'))
    except Exception:
        pass
    candidates += ['.oracle/webui-data/uploads', 'webui-data/uploads', '/app/backend/data/uploads']
    best, best_mt = None, 0.0
    cutoff = time.time() - max_age_hours * 3600
    for d in candidates:
        if not os.path.isdir(d):
            continue
        for p in _glob.glob(os.path.join(d, '*')):
            if not p.lower().endswith(('.wav', '.m4a', '.mp3', '.flac', '.ogg')):
                continue
            mt = os.path.getmtime(p)
            if mt > best_mt and mt >= cutoff:
                best, best_mt = p, mt
    return best


async def _resolve_media_bytes(ref: str) -> tuple[bytes, str]:
    """Bytes + suggested filename for a WebUI file ref (URL/id), an http(s) URL, or data."""
    if ref.startswith(('http://', 'https://')):
        import urllib.parse
        with urllib.request.urlopen(ref, timeout=120) as r:
            data = r.read()
        name = urllib.parse.urlparse(ref).path.rsplit('/', 1)[-1] or ('ref' + _sniff_ext(data))
        return data, name
    path = await _resolve_upload_path(ref)
    with open(path, 'rb') as fh:
        data = fh.read()
    return data, path.rsplit('/', 1)[-1]


async def _attach_file(request, user_model, chat_id, message_id, emitter,
                       data: bytes, content_type: str, filename: str, ftype: str):
    """Register arbitrary generated media as a WebUI file attached to the current chat message."""
    import io
    from fastapi import UploadFile
    from open_webui.utils.files import upload_file_handler
    from open_webui.models.chats import Chats
    from open_webui.utils.chat_id import is_saved_chat_id

    metadata = {'chat_id': chat_id, 'message_id': message_id} if chat_id and message_id else {}
    upload = UploadFile(file=io.BytesIO(data), filename=filename,
                        headers={'content-type': content_type})
    file_item = await upload_file_handler(request, file=upload, metadata=metadata, process=False, user=user_model)
    url = request.app.url_path_for('get_file_content_by_id', id=file_item.id)
    files = [{'type': ftype, 'url': url, 'name': filename}]
    if is_saved_chat_id(chat_id) and message_id:
        db_files = await Chats.add_message_files_by_id_and_message_id(chat_id, message_id, files)
        if db_files is not None:
            files = db_files
    if emitter and files:
        await emitter({'type': 'chat:message:files', 'data': {'files': files}})
    return url


def _yue_transcribe_sync(audio: bytes, filename: str) -> str:
    """Record a YuE2 /transcribe job and return the ABC score it produced."""
    import time
    boundary = 'oracleYueBoundary7f3a'
    head = (f'--{boundary}\r\nContent-Disposition: form-data; name="audio"; '
            f'filename="{filename}"\r\nContent-Type: application/octet-stream\r\n\r\n').encode()
    body = head + audio + f'\r\n--{boundary}--\r\n'.encode()
    req = urllib.request.Request(YUE_SERVER + '/transcribe', data=body,
                                 headers={'Content-Type': f'multipart/form-data; boundary={boundary}'})
    with urllib.request.urlopen(req, timeout=60) as r:
        job_id = json.load(r)['id']
    for _ in range(360):
        with urllib.request.urlopen(f'{YUE_SERVER}/job?id={job_id}', timeout=30) as r2:
            status = json.load(r2).get('status')
        if status == 'done':
            with urllib.request.urlopen(f'{YUE_SERVER}/job?id={job_id}&result=1', timeout=120) as r3:
                raw = r3.read()
            try:
                return json.loads(raw.decode())['abc']
            except Exception:
                m = re.search(rb'"abc"\s*:\s*"((?:[^"\\]|\\.)*)"', raw)
                if not m:
                    raise RuntimeError('transcribe returned no ABC score')
                return json.loads('"' + m.group(1).decode() + '"')
        if status in ('failed', 'cancelled'):
            raise RuntimeError('transcribe job ' + str(status))
        time.sleep(3)
    raise TimeoutError('transcribe timed out')


def _yue_synth_sync(payload: dict) -> tuple[bytes, str]:
    """Run a YuE2 /synth job and return (audio bytes, content_type)."""
    import time
    req = urllib.request.Request(YUE_SERVER + '/synth', data=json.dumps(payload).encode(),
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=60) as resp:
        job_id = json.load(resp)['id']
    for _ in range(720):
        with urllib.request.urlopen(f'{YUE_SERVER}/job?id={job_id}', timeout=30) as r2:
            status = json.load(r2).get('status')
        if status == 'done':
            with urllib.request.urlopen(f'{YUE_SERVER}/job?id={job_id}&result=1', timeout=300) as r3:
                raw = r3.read()
            break
        if status in ('failed', 'cancelled'):
            raise RuntimeError('music job ' + str(status))
        time.sleep(5)
    else:
        raise TimeoutError('music job timed out')
    boundary = raw.split(b'\r\n')[0].strip()
    if raw.startswith(b'--'):
        boundary = raw[:raw.find(b'\r\n')].strip()
    for part in raw.split(boundary):
        if b'audio/mpeg' in part[:2000] or b'audio/wav' in part[:2000]:
            header_end = part.find(b'\r\n\r\n')
            if header_end != -1:
                ct = 'audio/mpeg' if b'audio/mpeg' in part[:2000] else 'audio/wav'
                return part[header_end + 4:].rstrip(b'\r\n-'), ct
    raise RuntimeError('synth reply carried no audio payload')


class Tools:
    async def unload_specialists(self) -> str:
        """Free RAM by killing the CPU specialist llama-servers once they are no longer needed: MiroThinker (port 10121) and Hy-MT2 (port 10122). Owner directive: after finishing deep research / translation work these must NOT remain loaded — call this when done."""
        killed = []
        for port, name in ((10121, 'MiroThinker'), (10122, 'Hy-MT2')):
            r = await asyncio.to_thread(
                _run, ['/bin/sh', '-c', f'pkill -f "port {port}" && echo killed || echo none'],
                {'HOME': '/home/jan', 'PATH': '/usr/bin:/bin'}, 30)
            out = (r.stdout or b'').decode().strip()
            if 'killed' in out:
                killed.append(name)
        return ('Unloaded: ' + ', '.join(killed)) if killed else 'MiroThinker and Hy-MT2 were already unloaded.'

    async def list_models(self) -> str:
        """List every model with what it is, does and where it runs."""
        resp = await asyncio.to_thread(urllib.request.urlopen, ROUTER + '/models', timeout=30)
        names = ', '.join(m['id'] for m in json.load(resp)['data'])
        return (
            'chonk: AtomicChat NemoChonk Nano 95B-A7B uncensored Q4_K_M on Radeon GPU, three 512K slots, low/high/max reasoning — on demand. '
            'qwen4: Swift Heretic 35B MoE coding/reasoning LLM on GPU through Gufo — default chat assistant. Requesting Qwen or Chonk unloads the other. '
            'inkling: Mini-Unbound reasoning/vision LLM on GPU — reviews, image understanding. '
            'flash-next: Qwen Flash Next heavyweight reasoning on GPU. '
            'hy-mt2: 30B translation model on CPU. '
            'mirothinker: deep-research reasoning model on CPU. '
            'minicpm5/nanbeige/gemma4: smaller general LLMs on CPU. '
            'paddleocr: document OCR/extract on CPU. molmo3: geometry, depth, grounding on CPU. '
            'unlimited-svg: draws editable SVG images on CPU (use draw_svg).\n'
            'Media generation: for raster images use the built-in generate_image tool; for video the built-in '
            'generate_video tool; speak() produces speech audio, dub_voice() dubs/clones a voice (OmniVoice), '
            'compose_music() produces songs (YuE2), combine_av() muxes a video with one or more audio tracks '
            'into a single multi-audio mp4, draw_svg() only for vector SVG art. '
            'Attached audio/images/videos render in chat automatically.\n' + names)

    async def chat_model(self, model: str, prompt: str) -> str:
        """Delegate a prompt to another Oracle model. Valid model ids exactly: chonk, qwen4, inkling, flash-next, hy-mt2, mirothinker, minicpm5, nanbeige, gemma4, paddleocr, molmo3, unlimited-svg. Never invent ids or combine them with slashes. Only delegate when the task truly needs that specialist (translation=hy-mt2, deep research=mirothinker, vision/review=inkling); answer simple requests yourself."""
        return await chat(model, prompt)

    async def songe(self, command: str) -> str:
        """Songe learning: sleep (train now), status or undo."""
        r = await asyncio.to_thread(
            _run, ['/home/jan/.local/bin/songe', command],
            {'HOME': '/home/jan', 'PATH': '/home/jan/.local/bin:/usr/bin:/bin'}, 120)
        return (r.stdout or b'').decode(errors='replace') or (r.stderr or b'').decode(errors='replace')

    async def run_specialist(self, task: str, text: str) -> str:
        """Run a CPU specialist over HTTP. Tasks: 'research' = MiroThinker-1.7-mini (deep-research reasoning pipeline; input budget 64K tokens — long material gets truncated, keep prompts focused), 'translate' = Hy-MT2-30B-A3B (translation; input budget 32K tokens per call, chunk longer texts yourself), 'deep' = full copilot /research-style deep-research session (coordinator and Copilot workers use max reasoning) that spawns its own investigation, grounds itself first in the local docs/ knowledge base (oracle_rag_search), and consults the research AND translate specialists as tasks demand — best for thorough multi-part questions; slow (tens of minutes). DEEP RESEARCH ROUTING: when the user asks for deep research / a thorough investigated answer on anything beyond a simple lookup, prefer task='deep'; use 'research' for quick single-shot synthesis. Every specialist run first kills ComfyUI to free RAM/GPU for the CPU workload. UNLOAD RULE (owner directive): MiroThinker (port 10121) and Hy-MT2 (port 10122) must NOT stay resident — after the last specialist use in a conversation/task, run unload_specialists() so both llama-servers die. Use speak/compose_music/draw_svg for media."""
        # Free the render lane for every specialist run (CPU-heavy, RAM-hungry).
        try:
            req = urllib.request.Request(COMFY_CONTROL + '/kill', data=b'', method='POST')
            with urllib.request.urlopen(req, timeout=120):
                pass
        except Exception:
            pass  # bridge down or already dead: proceed anyway
        # Documented per-specialist input budgets (AGENTS.md): chars ~= tokens * 3.
        budgets = {'research': 64_000 * 3, 'translate': 32_000 * 3, 'deep': 64_000 * 3}
        limit = budgets.get(task)
        if limit and len(text) > limit:
            text = text[:limit] + '\n\n[truncated to specialist context budget]'
        if task == 'translate':
            return await chat('hy-mt2', text)
        if task == 'research':
            # MiroThinker is an agentic RL model: it answers by emitting <use_mcp_tool>
            # calls and expects tool results back. Give it the loop, or its raw
            # scratchpad XML becomes the "answer".
            import re as _re

            def _miro_round(messages):
                body = json.dumps({'model': 'mirothinker', 'messages': messages}).encode()
                req = urllib.request.Request(ROUTER + '/chat/completions', data=body,
                                             headers={'Content-Type': 'application/json'})
                for attempt in range(3):
                    with urllib.request.urlopen(req, timeout=1800) as r:
                        content = json.load(r)['choices'][0]['message'].get('content')
                    if content:
                        return content
                return ''

            def _strip_html(page):
                page = _re.sub(r'(?s)<(script|style)[^>]*>.*?</\1>', ' ', page)
                return _re.sub(r'\s+', ' ', _re.sub(r'<[^>]+>', ' ', page)).strip()

            def _fetch_tool_call(reply):
                """Execute the tool call MiroThinker emitted; return harness feed text."""
                m = _re.search(r'"q"\s*:\s*"([^"]{3,300})"', reply)
                if m and 'scrape' not in reply[:400]:
                    qs = urllib.parse.quote(m.group(1))
                    try:
                        with urllib.request.urlopen(f'http://127.0.0.1:8888/search?q={qs}&format=json',
                                                    timeout=30) as r:
                            data = json.load(r)
                        items = [f"{it.get('title', '')}\n{it.get('url', '')}\n{(it.get('content') or '')[:500]}"
                                 for it in (data.get('results') or [])[:6]]
                        return '\n\n'.join(items) if items else '(no results)'
                    except Exception as exc:
                        return f'(search failed: {exc})'
                u = _re.search(r'"url"\s*:\s*"(https?://[^"]+)"', reply)
                if u:
                    try:
                        req = urllib.request.Request(u.group(1), headers={'User-Agent': 'Mozilla/5.0'})
                        with urllib.request.urlopen(req, timeout=45) as r:
                            return _strip_html(r.read().decode('utf-8', 'replace'))[:8000]
                    except Exception as exc:
                        return f'(fetch failed: {exc})'
                if m:
                    qs = urllib.parse.quote(m.group(1))
                    try:
                        with urllib.request.urlopen(f'http://127.0.0.1:8888/search?q={qs}&format=json',
                                                    timeout=30) as r:
                            data = json.load(r)
                        items = [f"{it.get('title', '')}\n{it.get('url', '')}\n{(it.get('content') or '')[:500]}"
                                 for it in (data.get('results') or [])[:6]]
                        return '\n\n'.join(items) if items else '(no results)'
                    except Exception as exc:
                        return f'(search failed: {exc})'
                return '(could not execute requested tool; use google_search next)'

            messages = [
                {'role': 'system', 'content': (
                    'You run inside an autonomous research pipeline. When you need information, '
                    'emit your tool call (google_search or scrape_and_extract_info) as usual; the '
                    'harness executes it each turn and returns the content in <tool_response>. '
                    'Once you have enough evidence, write the complete synthesized prose answer. '
                    'Never end on an unanswered tool call.')},
                {'role': 'user', 'content': text},
            ]
            def _prose_only(reply):
                """Last-resort scrape of prose out of a pure-XML scratchpad."""
                clean = _re.sub(r'(?s)<use_mcp_tool>.*?</use_mcp_tool>', ' ', reply)
                return _re.sub(r'(?s)<\w+>.*?</\w+>', ' ', clean).strip()

            reply = ''
            for rnd in range(8):
                reply = await asyncio.to_thread(_miro_round, messages)
                if '<use_mcp_tool>' not in reply:
                    break
                hits = await asyncio.to_thread(_fetch_tool_call, reply)
                messages.append({'role': 'assistant', 'content': reply})
                tail = ('FINAL ROUND: no more tool calls allowed — write the complete prose '
                        'answer now.' if rnd >= 6 else
                        'Continue: search/scrape again if needed, otherwise write the final prose answer.')
                messages.append({'role': 'user', 'content':
                                 f'<tool_response>\n{hits[:12000]}\n</tool_response>\n{tail}'})
            # Evidence collected across the loop (every tool_response we fed back).
            evidence = '\n\n'.join(m['content'].split('<tool_response>', 1)[-1].rsplit('</tool_response>', 1)[0]
                                   for m in messages
                                   if m['role'] == 'user' and '<tool_response>' in m.get('content', ''))
            # Guaranteed prose round: MiroThinker rarely stops emitting tool calls on
            # its own, so if the loop ended on one, strip the harness framing entirely
            # and demand a plain single-shot answer from the gathered evidence.
            def _clean(c):
                c = _prose_only(c or '')
                return c if c and '<use_mcp_tool>' not in c else ''

            if '<use_mcp_tool>' in reply:
                single = [{'role': 'user', 'content': (
                    f'{text}\n\nResearch notes gathered so far:\n{evidence[-20000:]}\n\n'
                    'Write the complete final answer in prose now. Plain text only. '
                    'No tool calls, no XML, no scratchpad.')}]
                forced = _clean(await asyncio.to_thread(_miro_round, single))
                reply = forced or _clean(reply)
            if not reply.strip():
                # Last resort: MiroThinker refused to produce prose; synthesize its
                # evidence with the primary model instead of returning raw XML.
                reply = await chat('chonk', f'{text}\n\nResearch notes gathered:\n{evidence[-20000:]}\n\n'
                                             'Write the complete final answer in prose.')
            return reply
        if task == 'deep':
            def _job():
                body = json.dumps({'topic': text}).encode()
                req = urllib.request.Request(COMFY_CONTROL + '/deep-research', data=body,
                                             headers={'Content-Type': 'application/json'})
                with urllib.request.urlopen(req, timeout=5700) as r:
                    return json.load(r).get('output', '')
            return await asyncio.to_thread(_job)
        return f'Unknown specialist task: {task}. Use translate (Hy-MT2), research (MiroThinker), deep (copilot research session), speak, dub_voice, compose_music or draw_svg.'

    async def draw_svg(self, prompt: str, __request__=None, __user__=None, __event_emitter__=None,
                       __chat_id__=None, __message_id__=None) -> str:
        """ONLY for editable vector SVG artwork (logos, icons, illustrations as <svg> markup). For any raster/photo-style image use the built-in generate_image tool instead — never draw_svg for those. Always renders a FLUX raster first (the SVG model is image-to-SVG and cannot run without one), then redraws it as structured SVG and attaches it inline."""
        try:
            png = await asyncio.to_thread(_flux_raster, prompt)
            if len(png) < 10000 or not png.startswith(b'\x89PNG'):
                return (f'SVG drawing aborted: the FLUX raster step returned no usable image '
                        f'({len(png)} bytes). Retry, or use generate_image for a plain raster.')
            svg = await asyncio.to_thread(_svg_from_image, prompt, png)
        except Exception as exc:
            return f'SVG drawing failed: {exc}'
        from open_webui.utils.files import upload_image
        from open_webui.models.chats import Chats
        from open_webui.utils.chat_id import is_saved_chat_id
        from open_webui.models.users import UserModel

        user_model = UserModel(**__user__) if __user__ else None
        metadata = {'chat_id': __chat_id__, 'message_id': __message_id__} if __chat_id__ and __message_id__ else {}
        _, image_file = await upload_image(__request__, svg.encode('utf-8'), 'image/svg+xml', metadata, user_model)
        url = image_file['url']
        files = [{'type': 'image', 'url': url, 'name': 'oracle-svg.svg'}]
        if is_saved_chat_id(__chat_id__) and __message_id__:
            db_files = await Chats.add_message_files_by_id_and_message_id(__chat_id__, __message_id__, files)
            if db_files is not None:
                files = db_files
        if __event_emitter__ and files:
            await __event_emitter__({'type': 'chat:message:files', 'data': {'files': files}})
        return f'Editable SVG generated ({len(svg)} bytes of markup) and attached to the chat; it renders inline above. It is vector art, not a raster photo.'

    async def speak(self, text: str, __request__=None, __user__=None, __event_emitter__=None,
                    __chat_id__=None, __message_id__=None) -> str:
        """Generate speech audio (voice-over) from text with OmniVoice TTS and attach it to the chat as a playable audio file. Optional voice style via instruct: comma-separated items from {male, female, child, elderly, teenager, young adult, middle-aged, high pitch, low pitch, moderate pitch, very high pitch, very low pitch, whisper, american accent, british accent, indian accent, ...}."""
        body = json.dumps({'text': text}).encode()
        req = urllib.request.Request(TTS_SERVER + '/tts', data=body,
                                     headers={'Content-Type': 'application/json'})

        def _job():
            with urllib.request.urlopen(req, timeout=900) as resp:
                return resp.read()

        try:
            audio = await asyncio.to_thread(_job)
        except Exception as exc:
            return 'TTS failed: ' + str(exc)[:400]
        from open_webui.models.users import UserModel
        user_model = UserModel(**__user__) if __user__ else None
        url = await attach_audio(__request__, user_model, __chat_id__, __message_id__, __event_emitter__,
                                 audio, 'audio/wav', '.wav')
        return (f'Speech generated ({len(audio)} bytes). ' + _inline_media('audio', url))

    async def transcribe_audio(self, audio_url: str = '', language: str = '',
                               __request__=None) -> str:
        """Speech-to-text: transcribe an audio or video file to text using the local Whisper large-v3-turbo engine (multilingual, incl. Czech). Pass the URL/id of a file attached in this chat (from message files), an http(s) URL, or leave audio_url empty to transcribe the most recently uploaded audio file. language: optional ISO code (e.g. 'en', 'cs'); auto-detected when omitted. Returns the transcript."""
        import tempfile
        from open_webui.routers.audio import transcribe as webui_transcribe

        if audio_url:
            data, name = await _resolve_media_bytes(audio_url)
        else:
            recent = _recent_uploads_audio()
            if not recent:
                return 'No audio_url given and no recent audio upload found.'
            with open(recent, 'rb') as fh:
                data, name = fh.read(), recent.rsplit('/', 1)[-1]
        ext = '.' + (name.rsplit('.', 1)[-1].lower() if '.' in name else 'wav')
        tmp = tempfile.NamedTemporaryFile(suffix=ext, delete=False)
        try:
            tmp.write(data)
            tmp.close()
            result = await webui_transcribe(__request__, tmp.name,
                                            {'language': language} if language else None)
            return result['text'] or '(no speech detected)'
        finally:
            os.unlink(tmp.name)

    async def remove_background(self, image_url: str = '', __request__=None, __user__=None,
                                __event_emitter__=None, __chat_id__=None, __message_id__=None) -> str:
        """Remove the background from an image with BiRefNet segmentation matting, returning a transparent-background RGBA PNG. Pass the URL/id of an image attached in this chat, an http(s) URL, or a WebUI file reference; leave empty to use the most recently attached image. Use when the user wants a cut-out subject (stickers, logos, composites)."""
        import json as _json
        import tempfile
        if image_url:
            data, name = await _resolve_media_bytes(image_url)
        else:
            ups = sorted((f for f in __import__('glob').glob('/home/jan/frankenstein/.oracle/webui-data/uploads/*') ), key=os.path.getmtime, reverse=True)
            if not ups:
                return 'No image_url given and no recent upload found.'
            with open(ups[0], 'rb') as fh:
                data = fh.read()
            name = ups[0].rsplit('/', 1)[-1]
        # upload into ComfyUI input dir
        boundary = 'oracleBR'
        body = (f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="bgsrc.png"\r\n'
                f'Content-Type: image/png\r\n\r\n').encode() + data + f'\r\n--{boundary}--\r\n'.encode()
        req = urllib.request.Request(COMFYUI + '/upload/image', data=body,
                                     headers={'Content-Type': f'multipart/form-data; boundary={boundary}'})
        with urllib.request.urlopen(req, timeout=60) as r:
            upname = _json.load(r)['name']
        wf = {
            '1': {'class_type': 'LoadImage', 'inputs': {'image': upname}},
            '2': {'class_type': 'LoadBackgroundRemovalModel', 'inputs': {'bg_removal_name': 'birefnet_v2_cod_bf16.safetensors'}},
            '3': {'class_type': 'RemoveBackground', 'inputs': {'bg_removal_model': ['2', 0], 'image': ['1', 0]}},
            '4': {'class_type': 'SaveImage', 'inputs': {'filename_prefix': 'oracle-nobg', 'images': ['3', 0]}},
        }
        req = urllib.request.Request(COMFYUI + '/prompt', data=_json.dumps({'prompt': wf}).encode(),
                                     headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=60) as r:
            pid = _json.load(r)['prompt_id']
        png = None
        for _ in range(120):
            time.sleep(2)
            with urllib.request.urlopen(f'{COMFYUI}/history/{pid}', timeout=30) as r:
                hist = _json.load(r)
            if pid in hist:
                for node_out in hist[pid].get('outputs', {}).values():
                    for img in node_out.get('images', []):
                        qs = urllib.parse.urlencode({'filename': img['filename'],
                                                     'subfolder': img.get('subfolder', ''), 'type': 'output'})
                        with urllib.request.urlopen(f'{COMFYUI}/view?{qs}', timeout=60) as r2:
                            png = r2.read()
                break
        if png is None:
            return 'Background removal timed out — try check_render style retry later.'
        from open_webui.models.users import UserModel
        user_model = UserModel(**__user__) if __user__ else None
        url = await _attach_file(__request__, user_model, __chat_id__, __message_id__,
                                 __event_emitter__, png, 'image/png', 'transparent.png')
        return (f'Background removed ({len(png)} bytes, transparent PNG). Attach it or tell the user. '
                + _inline_media('image', url))

    async def combine_images(self, image_urls: list[str], prompt: str, steps: int = 8,
                             __request__=None, __user__=None, __event_emitter__=None,
                             __chat_id__=None, __message_id__=None) -> str:
        """FLUX-free image compositing/editing with Qwen-Image-Edit: feed one or more images plus an instruction and get ONE new image where the instruction has been applied (put subjects from A and B onto a couch, restyle, add/remove objects). image_urls: WebUI file urls/ids of 1-3 images in order ('first photo', 'second photo' semantics); prompt describes the edit. Renders locally with Qwen-Image-Edit-2511 Lightning (~2-4 min). Returns the composited PNG."""
        import tempfile
        tmpdir = tempfile.mkdtemp(prefix='oracle-edit-')
        args = ['/home/jan/frankenstein/.oracle/runtimes/torch-2.12.0-rocm7.14.0/bin/python',
                '/home/jan/frankenstein/scripts/oracle-edit.py',
                '--steps', str(steps), '--out', os.path.join(tmpdir, 'out.png')]
        for i, ref in enumerate(image_urls[:3]):
            data, name = await _resolve_media_bytes(ref)
            p = os.path.join(tmpdir, f'ref{i}{os.path.splitext(name)[1] or ".png"}')
            with open(p, 'wb') as fh:
                fh.write(data)
            args += ['--img', p]
        args += ['--prompt', prompt]
        proc = await asyncio.create_subprocess_exec(*args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=1500)
        result_png = os.path.join(tmpdir, 'out.png')
        if proc.returncode != 0 or not os.path.exists(result_png):
            return f'Edit render failed: {(out or b"").decode(errors="replace")[-300:]}'
        with open(result_png, 'rb') as fh:
            png = fh.read()
        from open_webui.models.users import UserModel
        user_model = UserModel(**__user__) if __user__ else None
        url = await _attach_file(__request__, user_model, __chat_id__, __message_id__,
                                 __event_emitter__, png, 'image/png', 'kontext-result.png')
        return (f'Composite done ({len(png)} bytes). Tell the user briefly, then ' + _inline_media('image', url))

    async def check_render(self, prompt_id: str, __request__=None, __user__=None,
                           __event_emitter__=None, __chat_id__=None, __message_id__=None) -> str:
        """Fetch the outcome of a ComfyUI render by prompt_id (returned by generate_video_i2v when its polling window expired). If the job finished, attaches the video to this chat; if still running, reports progress; on error returns the failure message."""
        import json as _json
        with urllib.request.urlopen(f'{COMFYUI}/history/{prompt_id}', timeout=30) as r:
            entry = _json.load(r).get(prompt_id)
        if not entry:
            return f'Unknown prompt_id {prompt_id} — ComfyUI has no history for it (restart wiped it?).'
        status = entry.get('status', {})
        if status.get('status_str') == 'error':
            errs = [m[1] for m in status.get('messages', []) if m[0] == 'execution_error']
            return f'Render failed: {(errs[0].get("exception_message", "unknown") if errs else "unknown")[:300]}'
        out_file = sub = ''
        for node_out in entry.get('outputs', {}).values():
            vids = node_out.get('images') or node_out.get('videos') or node_out.get('gifs') or []
            if vids:
                out_file, sub = vids[0]['filename'], vids[0].get('subfolder', '')
        if not out_file:
            msgs = status.get('messages', [])
            last = msgs[-1][0] if msgs else '?'
            return f'Still rendering (last event: {last}). Call check_render("{prompt_id}") again later.'
        qs = urllib.parse.urlencode({'filename': out_file, 'subfolder': sub, 'type': 'output'})
        with urllib.request.urlopen(f'{COMFYUI}/view?{qs}', timeout=120) as r:
            data = r.read()
        from open_webui.models.users import UserModel
        user_model = UserModel(**__user__) if __user__ else None
        url = await _attach_file(__request__, user_model, __chat_id__, __message_id__,
                                 __event_emitter__, data, 'video/mp4', out_file.rsplit('/', 1)[-1])
        return (f'Render complete ({len(data)} bytes). Tell the user in one short sentence, then '
                + _inline_media('video', url))

    async def comfyui_power(self, action: str = 'status') -> str:
        """Power control for the ComfyUI media backend on the host. action: 'status' reports whether it is running; 'kill' hard-shuts it down (stops the service, frees all GPU-backed RAM, wipes the queue — nothing renders until something starts it again); 'start' brings it back and waits until the API answers. Any image/video/sound generation afterwards auto-starts it if it is dead."""
        import json as _json
        if action.strip().lower() == 'status':
            with urllib.request.urlopen(COMFY_CONTROL + '/status', timeout=10) as r:
                st = _json.load(r)
            return 'ComfyUI is running.' if st.get('running') else 'ComfyUI is DOWN (killed or crashed). Generation calls will auto-start it, or use action="start" now.'
        req = urllib.request.Request(f'{COMFY_CONTROL}/{action.strip().lower()}', data=b'', method='POST')
        with urllib.request.urlopen(req, timeout=1500) as r:
            res = _json.load(r)
        verb = 'shut down' if action.strip().lower() == 'kill' else 'started'
        tail = (res.get('output') or '').strip()[-400:]
        state = 'running' if res.get('running') else 'DOWN'
        return f'ComfyUI {verb} (state: {state}). {tail}'

    async def send_email(self, to: str, subject: str, body: str) -> str:
        """Send an email notification via the local mail server (relayed out through Brevo; free tier 300/day — batch notifications, never spam). Notify the owner after finishing deep research runs, complex multi-step tasks, and finished animations/renders/music. Default recipient when the owner means themselves: jindra12.underdark@gmail.com."""
        import json as _json
        payload = _json.dumps({'to': to, 'subject': subject, 'body': body}).encode()
        req = urllib.request.Request(COMFY_CONTROL + '/email', data=payload,
                                     headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=60) as r:
            res = _json.load(r)
        return res.get('output', '') if res.get('rc') == 0 else f'email failed: {res}'

    async def brief_tasks(self, cmd: str, id: str = '', name: str = '', at: str = '', topic: str = '', disabled: bool = False, force: bool = False) -> str:
        """Manage scheduled daily agent tasks (all times Prague local). Finished tasks email their full brief to the owner automatically. cmd: 'list' shows tasks; 'add' needs name+at(HH:MM)+topic; 'edit' needs id and optionally at/topic/disabled=true/false; 'remove' needs id; 'run' executes a task now (force=true re-runs even if already done today)."""
        import json as _json
        payload = _json.dumps({'cmd': cmd.strip(), 'id': id, 'name': name, 'at': at,
                               'topic': topic, 'disabled': disabled, 'force': force}).encode()
        req = urllib.request.Request(COMFY_CONTROL + '/tasks', data=payload,
                                     headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=3700) as r:
            res = _json.load(r)
        return res.get('output', '') if res.get('rc') == 0 else f'task op failed: {res}'

    async def dub_voice(self, text: str, voice: str = '', ref_audio_url: str = '',
                        ref_text: str = '', tempo: float = 1.0, __request__=None, __user__=None,
                        __event_emitter__=None, __chat_id__=None, __message_id__=None) -> str:
        """Dub/voice-over text in a chosen or cloned voice and attach it as playable audio. Cloned dubs (ref_audio_url set) run on Chatterbox (Resemble AI), which transfers timbre AND regional accent well even from short (~10-20s) references; exaggeration ~0.6 gives natural emotion. F5-TTS is the fallback clone engine, OmniVoice handles non-cloned designed voices. ref_audio_url: URL of a reference speech clip to clone that exact voice (dubbing); ref_text: transcript of the reference clip (improves F5 cloning). voice (OmniVoice path only): comma-separated items from the FIXED instruct vocabulary — accents (american/british/australian/canadian/chinese/indian/japanese/korean/portuguese/russian), pitch (very high/high/moderate/low/very low pitch), age (child/teenager/young adult/middle-aged/elderly), gender (male/female), whisper; at most ONE per category. tempo: delivery speed factor for the OmniVoice path (atempo post-stretch); Chatterbox ignores it — slow the delivery with punctuation instead. Punctuation (ellipses, commas, short sentences) adds natural pauses."""
        if ref_audio_url:
            # Clone via Chatterbox first (best accent/timbre transfer on short refs);
            # F5-TTS and OmniVoice are fallbacks.
            import uuid as _uuid
            data, name = await _resolve_media_bytes(ref_audio_url)
            staged = f'dubref-{_uuid.uuid4().hex[:8]}' + _sniff_ext(data)
            with open('/app/backend/data/uploads/' + staged, 'wb') as fh:
                fh.write(data)
            host_path = '/home/jan/frankenstein/.oracle/webui-data/uploads/' + staged

            def _cb_job():
                payload = json.dumps({'text': text, 'ref_audio_path': host_path,
                                      'exaggeration': 0.6}).encode()
                req = urllib.request.Request(CHATTERBOX_SERVER + '/tts', data=payload,
                                             headers={'Content-Type': 'application/json'})
                with urllib.request.urlopen(req, timeout=900) as resp:
                    return resp.read()

            def _f5_job():
                payload = json.dumps({'text': text, 'ref_audio_path': host_path,
                                      'ref_text': ref_text or '',
                                      'speed': max(0.5, min(2.0, tempo)) if tempo else 1.0}).encode()
                req = urllib.request.Request(F5_SERVER + '/tts', data=payload,
                                             headers={'Content-Type': 'application/json'})
                with urllib.request.urlopen(req, timeout=900) as resp:
                    return resp.read()

            try:
                audio = await asyncio.to_thread(_cb_job)
                from open_webui.models.users import UserModel
                user_model = UserModel(**__user__) if __user__ else None
                url = await attach_audio(__request__, user_model, __chat_id__, __message_id__,
                                         __event_emitter__, audio, 'audio/wav', '.wav')
                return (f'Dubbed speech generated (Chatterbox, cloned from the reference clip; '
                        f'{len(audio)} bytes). Tell the user in one short sentence, then '
                        + _inline_media('audio', url))
            except Exception:
                pass  # fall back to F5-TTS, then OmniVoice below
            try:
                audio = await asyncio.to_thread(_f5_job)
                from open_webui.models.users import UserModel
                user_model = UserModel(**__user__) if __user__ else None
                url = await attach_audio(__request__, user_model, __chat_id__, __message_id__,
                                         __event_emitter__, audio, 'audio/wav', '.wav')
                spd = f', speed x{tempo:g}' if tempo and abs(tempo - 1.0) > 0.01 else ''
                return (f'Dubbed speech generated (F5-TTS, cloned from the reference clip{spd}; '
                        f'{len(audio)} bytes). Tell the user in one short sentence, then '
                        + _inline_media('audio', url))
            except Exception:
                pass  # fall back to the OmniVoice path below
        body = {'text': text, 'instruct': voice or None}
        if ref_audio_url:
            # OmniVoice can't fetch auth'd WebUI URLs; stage the reference in
            # the mounted uploads dir and hand the server a host-local path.
            import uuid as _uuid
            data, name = await _resolve_media_bytes(ref_audio_url)
            staged = f'dubref-{_uuid.uuid4().hex[:8]}{_sniff_ext(data)}'
            with open('/app/backend/data/uploads/' + staged, 'wb') as fh:
                fh.write(data)
            body['ref_audio_path'] = '/home/jan/frankenstein/.oracle/webui-data/uploads/' + staged
        else:
            body.update({'ref_audio_url': None, 'ref_text': None})
        body['ref_text'] = ref_text or None
        req = urllib.request.Request(TTS_SERVER + '/tts', data=json.dumps(body).encode(),
                                     headers={'Content-Type': 'application/json'})

        def _job():
            with urllib.request.urlopen(req, timeout=900) as resp:
                return resp.read()

        try:
            audio = await asyncio.to_thread(_job)
        except Exception as exc:
            # OmniVoice 500s on unsupported style combos (e.g. echo/reverb instructs).
            # Retry once with the auto voice before giving up so a dub always lands.
            detail = str(exc)[:200]
            if voice or ref_audio_url:
                # Retry once without instruct (keep the cloned reference if any)
                body2 = {'text': text, 'instruct': None,
                         'ref_text': None}
                if ref_audio_path_body := body.get('ref_audio_path'):
                    body2['ref_audio_path'] = ref_audio_path_body
                body2 = json.dumps(body2).encode()
                req2 = urllib.request.Request(TTS_SERVER + '/tts', data=body2,
                                              headers={'Content-Type': 'application/json'})

                def _job2():
                    with urllib.request.urlopen(req2, timeout=900) as resp:
                        return resp.read()

                try:
                    audio = await asyncio.to_thread(_job2)
                    voice = ''
                except Exception as exc2:
                    return f'Dubbing failed (styled attempt: {detail}; fallback: {str(exc2)[:200]})'
            else:
                return 'Dubbing failed: ' + detail
        from open_webui.models.users import UserModel
        user_model = UserModel(**__user__) if __user__ else None
        if tempo and abs(tempo - 1.0) > 0.01:
            def _stretch():
                import subprocess as _sp, tempfile as _tf
                src = _tf.NamedTemporaryFile(suffix='.wav', delete=False)
                src.write(audio); src.close()
                out = src.name + '-slow.wav'
                r = _sp.run(['ffmpeg', '-y', '-i', src.name, '-filter:a', f'atempo={max(0.5, min(2.0, tempo))}',
                             '-ar', '24000', out], capture_output=True, timeout=300)
                os.unlink(src.name)
                if r.returncode != 0:
                    raise RuntimeError((r.stderr or b'').decode(errors='replace')[-200:])
                with open(out, 'rb') as fh:
                    data = fh.read()
                os.unlink(out)
                return data
            audio = await asyncio.to_thread(_stretch)
        url = await attach_audio(__request__, user_model, __chat_id__, __message_id__, __event_emitter__,
                                 audio, 'audio/wav', '.wav')
        mode = 'cloned from the reference clip' if ref_audio_url else ('designed voice: ' + voice if voice else 'auto voice; requested style unsupported by OmniVoice')
        spd = f', tempo x{tempo:g}' if tempo and abs(tempo - 1.0) > 0.01 else ''
        return (f'Dubbed speech generated ({mode}{spd}; {len(audio)} bytes). Tell the user in one short sentence, then '
                + _inline_media('audio', url))

    async def compose_music(self, style: str, lyrics: str = '', duration: float = 20.0,
                            __request__=None, __user__=None, __event_emitter__=None,
                            __chat_id__=None, __message_id__=None) -> str:
        """Compose a music track with the YuE2 model and attach it to the chat as a playable audio file. style: genre/mood tags; lyrics: optional [verse]/[chorus] structured lyrics."""
        request_body = json.dumps({'style': style, 'lyrics': lyrics or '[verse]\nplaceholder',
                                   'duration': duration, 'output_format': 'mp3'}).encode()
        req = urllib.request.Request(YUE_SERVER + '/synth', data=request_body,
                                     headers={'Content-Type': 'application/json'})

        def _job():
            with urllib.request.urlopen(req, timeout=60) as resp:
                job_id = json.load(resp)['id']
            import time
            for _ in range(360):
                with urllib.request.urlopen(f'{YUE_SERVER}/job?id={job_id}', timeout=30) as r2:
                    status = json.load(r2).get('status')
                if status == 'done':
                    with urllib.request.urlopen(f'{YUE_SERVER}/job?id={job_id}&result=1', timeout=300) as r3:
                        return r3.read()
                if status in ('failed', 'cancelled'):
                    raise RuntimeError('music job ' + str(status))
                time.sleep(5)
            raise TimeoutError('music job timed out')

        try:
            raw = await asyncio.to_thread(_job)
        except Exception as exc:
            return f'Music generation failed: {exc}. Is the YuE2 server (port 8087) running?'
        # Response is multipart/mixed: JSON replay part, then the MP3 part. Extract the audio.
        boundary = raw.split(b'\r\n')[0].strip()
        if raw.startswith(b'--'):
            boundary = raw[:raw.find(b'\r\n')].strip()
        parts = raw.split(boundary)
        audio = None
        for part in parts:
            if b'audio/mpeg' in part[:2000] or b'audio/wav' in part[:2000]:
                header_end = part.find(b'\r\n\r\n')
                if header_end != -1:
                    audio = part[header_end + 4:].rstrip(b'\r\n-')
                    content_type = 'audio/mpeg' if b'audio/mpeg' in part[:2000] else 'audio/wav'
                    break
        if not audio or len(audio) < 1000:
            return 'Music generated but the audio payload could not be extracted.'
        from open_webui.models.users import UserModel
        user_model = UserModel(**__user__) if __user__ else None
        ext = '.mp3' if locals().get('content_type') == 'audio/mpeg' else '.wav'
        url = await attach_audio(__request__, user_model, __chat_id__, __message_id__, __event_emitter__,
                                 audio, locals().get('content_type', 'audio/mpeg'), ext)
        return (f'Music track generated ({len(audio)} bytes). ' + _inline_media('audio', url))

    async def combine_av(self, video_url: str, audio_urls: str,
                         __request__=None, __user__=None, __event_emitter__=None,
                         __chat_id__=None, __message_id__=None) -> str:
        """Combine one video clip with one or more audio tracks into a single mp4 file carrying multiple selectable audio streams (e.g. speech narration plus a music bed as separate tracks). video_url: WebUI file URL or id of the video (from generate_video or an uploaded file). audio_urls: comma-separated WebUI file URLs or ids of two or more audio tracks (from speak/dub_voice/compose_music/uploaded files); track order is preserved."""
        refs = [r.strip() for r in re.split(r'[,\s]+', audio_urls or '') if r.strip()]
        if not refs:
            return 'combine_av needs at least one audio track in audio_urls.'
        try:
            paths = [await _resolve_upload_path(video_url)] + [await _resolve_upload_path(r) for r in refs]
        except Exception as exc:
            return f'combine_av failed to resolve inputs: {exc}. Pass file URLs/ids exactly as returned by generate_video/speak/dub_voice/compose_music.'

        def _mux():
            import tempfile
            import uuid as _uuid

            def _dur(p):
                r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                    '-of', 'csv=p=0', p], capture_output=True, text=True, timeout=60)
                try:
                    return float(r.stdout.strip())
                except ValueError:
                    return 0.0

            out = f'/tmp/oracle-combined-{_uuid.uuid4().hex[:8]}.mp4'
            cmd = ['ffmpeg', '-y']
            for p in paths:
                cmd += ['-i', p]
            # Match final length to the primary audio track: trim an overlong
            # video, or clone-freeze-pad a short one so A/V never drift apart.
            vd, ad = _dur(paths[0]), max([_dur(p) for p in paths[1:]] or [0])
            if vd > ad + 0.4:
                cmd += ['-t', f'{ad:.3f}']
            elif ad > vd + 0.4:
                cmd += ['-vf', f'tpad=stop_mode=clone:stop_duration={ad - vd + 0.05:.3f}',
                        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20']
            cmd += ['-map', '0:v:0']
            for i in range(1, len(paths)):
                cmd += ['-map', f'{i}:a:0']
            cmd += ['-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', out]
            r = subprocess.run(cmd, capture_output=True, timeout=600)
            if r.returncode != 0:
                raise RuntimeError((r.stderr or b'').decode(errors='replace')[-300:])
            with open(out, 'rb') as fh:
                data = fh.read()
            os.unlink(out)
            return data

        try:
            combined = await asyncio.to_thread(_mux)
        except Exception as exc:
            return f'combine_av muxing failed: {exc}'
        from open_webui.models.users import UserModel
        user_model = UserModel(**__user__) if __user__ else None
        url = await _attach_video(__request__, user_model, __chat_id__, __message_id__, __event_emitter__,
                                  combined, 'oracle-combined.mp4')
        return (f'Combined mp4 ready ({len(combined)} bytes, video + {len(refs)} separate audio streams). '
                f'Tell the user the tracks are selectable in the player, then ' + _inline_media('video', url))

    async def sing_cover(self, reference_audio_url: str, lyrics: str = '', style: str = '',
                         duration: float = 30.0,
                         __request__=None, __user__=None, __event_emitter__=None,
                         __chat_id__=None, __message_id__=None) -> str:
        """Make a recording sing: transcribes the melody/score of any audio or video clip (someone's voice humming, an uploaded song, any recording) with the YuE2 SheetSage2/MERT stack, then renders a full sung cover with the given lyrics and style on that melody. reference_audio_url: WebUI file URL/id or http(s) URL of the source recording (10-120 s works best). lyrics: lines to sing; style: genre/mood tags; empty lyrics keeps the original words where transcribable."""
        try:
            data, name = await _resolve_media_bytes(reference_audio_url)
        except Exception as exc:
            return f'sing_cover could not read the reference audio: {exc}'
        if len(data) < 20000:
            return 'sing_cover reference too small to contain audio.'
        try:
            abc = await asyncio.to_thread(_yue_transcribe_sync, data, name)
        except Exception as exc:
            return f'sing_cover transcription failed: {exc}'
        payload = {'style': style, 'lyrics': lyrics or '[verse]\nla la la', 'abc': abc,
                   'cot': 'full', 'duration': duration, 'output_format': 'mp3'}
        try:
            audio, ct = await asyncio.to_thread(_yue_synth_sync, payload)
        except Exception as exc:
            return f'sing_cover rendering failed: {exc}'
        from open_webui.models.users import UserModel
        user_model = UserModel(**__user__) if __user__ else None
        ext = '.mp3' if ct == 'audio/mpeg' else '.wav'
        url = await attach_audio(__request__, user_model, __chat_id__, __message_id__, __event_emitter__,
                                 audio, ct, ext)
        return (f'Sung cover rendered from the reference recording ({len(audio)} bytes, score transcribed OK). '
                + _inline_media('audio', url))

    async def make_chart(self, data: str, filename: str = '',
                         __request__=None, __user__=None, __event_emitter__=None,
                         __chat_id__=None, __message_id__=None) -> str:
        """Create an interactive chart from data and attach it as a self-contained HTML file (Plotly: zoom, hover, pan, legend toggles). data is a JSON object: {"kind": "bar"|"line"|"scatter"|"pie"|"area"|"heatmap", "title": str, "x": [labels...], "series": [{"name": str, "y": [numbers...]}, ...]}. For multiple x-axes use one series per axis set; pie takes labels in x and values in the single series' y. Example kinds cover 95% of needs; for exotic visuals write the Plotly spec yourself and pass it via render_visualization."""
        import json as _json
        try:
            spec = _json.loads(data)
        except Exception as e:
            return f'make_chart: invalid JSON data ({e})'
        kind = str(spec.get('kind', 'bar')).lower()
        traces = []
        for s in spec.get('series', []):
            t = {'type': kind if kind != 'area' else 'scatter', 'name': s.get('name', ''),
                 'y': s.get('y', [])}
            if kind == 'area':
                t['fill'] = 'tozeroy'
            if kind in ('line', 'area', 'scatter'):
                t['mode'] = 'markers+lines' if kind == 'scatter' else 'lines'
                t['x'] = spec.get('x', list(range(len(t['y']))))
            elif kind == 'pie':
                t['labels'] = spec.get('x', [])
            traces.append(t)
        if not traces:
            return 'make_chart: data.series is empty'
        name = (filename.strip().rsplit('/', 1)[-1] if filename else 'chart') 
        if not name.lower().endswith('.html'):
            name += '.html'
        html = (
            '<!doctype html><html><head><meta charset="utf-8"><title>' + _json.dumps(str(spec.get("title", ""))).strip('"') +
            '</title><script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>'
            '<style>body{margin:0;background:#131318;color:#eee;font-family:sans-serif}'
            '#c{width:100vw;height:100vh}</style></head><body><div id="c"></div><script>'
            'Plotly.newPlot("c",' + _json.dumps(traces) + ','
            '{"title":' + _json.dumps(str(spec.get('title', ''))) +
            ',"paper_bgcolor":"#131318","plot_bgcolor":"#1a1a22","font":{"color":"#ddd"},'
            '"legend":{"orientation":"h"},"xaxis":{"gridcolor":"#333"},"yaxis":{"gridcolor":"#333"}},'
            '{"responsive":true});</script></body></html>')
        from open_webui.models.users import UserModel
        user_model = UserModel(**__user__) if __user__ else None
        url = await _attach_file(__request__, user_model, __chat_id__, __message_id__,
                                 __event_emitter__, html.encode(), 'text/html', name, 'file')
        return (f'Interactive chart attached ({len(html)} bytes) — opens in the browser with full '
                f'Plotly interactivity. Tell the user in one short sentence, then ' + _inline_media('file', url))

    async def probe_media(self, file_url: str) -> str:
        """Measure a media file (video, audio or image-as-video): returns duration in seconds, resolution, fps and each stream's codec. Use BEFORE combining audio with video to match lengths exactly, before choosing generate_video_i2v seconds, and whenever you need the real length of a generated dub/clip instead of guessing. file_url: WebUI file URL/id or http(s) URL."""
        try:
            path = await _resolve_upload_path(file_url)
        except Exception as exc:
            return f'probe_media could not resolve {file_url}: {exc}'

        def _probe():
            r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries',
                                'format=duration:stream=index,codec_type,codec_name,width,height,r_frame_rate,nb_frames',
                                '-of', 'json', path], capture_output=True, text=True, timeout=120)
            return json.loads(r.stdout or '{}')

        try:
            info = await asyncio.to_thread(_probe)
        except Exception as exc:
            return f'probe_media failed: {exc}'
        dur = (info.get('format') or {}).get('duration')
        lines = []
        for st in info.get('streams', []):
            if st.get('codec_type') == 'video':
                res = f"{st.get('width')}x{st.get('height')}" if st.get('width') else ''
                lines.append(f"video: {st.get('codec_name')} {res} {st.get('r_frame_rate')} fps, {st.get('nb_frames')} frames")
            elif st.get('codec_type') == 'audio':
                lines.append(f"audio: {st.get('codec_name')}")
        head = f'duration: {float(dur):.3f}s' if dur else 'duration: unknown'
        return f'{head}\n' + '\n'.join(lines)

    async def split_av(self, video_url: str,
                       __request__=None, __user__=None, __event_emitter__=None,
                       __chat_id__=None, __message_id__=None) -> str:
        """Split a media file into its separately editable pieces: every audio track extracted as its own audio file plus the silent video-only file. Use to re-edit audio and picture independently, then join them back with combine_av. Accepts video, audio and webm files (WebUI file URL/id)."""
        path = await _resolve_upload_path(video_url)

        def _probe():
            r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries',
                                'stream=index,codec_type,codec_name:format=format_name,format=duration',
                                '-of', 'json', path], capture_output=True, text=True, timeout=120)
            return json.loads(r.stdout or '{}')

        def _extract(specs: list[tuple[list[str], str]]) -> list[tuple[bytes, str]]:
            import tempfile
            out_files = []
            for args, suffix in specs:
                with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tf:
                    out = tf.name
                cmd = ['ffmpeg', '-y', '-i', path] + args + [out]
                r = subprocess.run(cmd, capture_output=True, timeout=600)
                if r.returncode != 0:
                    os.unlink(out)
                    raise RuntimeError((r.stderr or b'').decode(errors='replace')[-300:])
                with open(out, 'rb') as fh:
                    out_files.append((fh.read(), suffix.lstrip('.')))
                os.unlink(out)
            return out_files

        try:
            info = _probe()
            streams = info.get('streams', [])
            videos = [s for s in streams if s.get('codec_type') == 'video']
            audios = [s for s in streams if s.get('codec_type') == 'audio']
            if not videos and not audios:
                return 'split_av found no audio or video streams in that file.'
            vcodec = (videos[0].get('codec_name') or '') if videos else ''
            vsuffix = {'.mp4': 'h264', '.hevc': 'h265', '.vp9': '.webm'}
            vidspec = (['-map', '0:v:0', '-c:v', 'copy'],
                       '.mp4' if vcodec in ('h264', 'hevc', 'mpeg4') else ('.webm' if vcodec == 'vp9' else '.mkv'))
            specs = []
            names = []
            for i, a in enumerate(audios):
                codec = a.get('codec_name') or ''
                label = f'track{i + 1}-{codec}'
                if codec in ('aac', 'mp3'):
                    specs.append((['-map', f'0:a:{i}', '-c:a', 'copy'], '.m4a' if codec == 'aac' else '.mp3'))
                else:
                    specs.append((['-map', f'0:a:{i}', '-c:a', 'libmp3lame', '-b:a', '192k'], '.mp3'))
                names.append(label)
            results = _extract(specs + ([vidspec] if videos else []))
        except Exception as exc:
            return f'split_av failed: {exc}'

        from open_webui.models.users import UserModel
        user_model = UserModel(**__user__) if __user__ else None
        links = []
        for (data, fmt), label in zip(results, names + (['video-only'] if videos else [])):
            if fmt in ('mp4', 'webm', 'mkv'):
                url = await _attach_file(__request__, user_model, __chat_id__, __message_id__,
                                         __event_emitter__, data, 'video/' + ('webm' if fmt == 'webm' else fmt),
                                         f'oracle-split-{label}.{fmt}', 'video')
            else:
                url = await attach_audio(__request__, user_model, __chat_id__, __message_id__,
                                         __event_emitter__, data, 'audio/mpeg', '.' + fmt)
            links.append(f'- {label}: {_inline_media("video" if fmt in ("mp4","webm","mkv") else "audio", url)}')
        summary = (f'Split into {len(audios)} audio track(s)' + (f' + silent video ({vcodec})' if videos else '') + '.')
        return summary + '\nInclude these lines verbatim in your reply:\n' + '\n'.join(links)

    async def sample_frames(self, video_url: str, count: int = 10,
                            __request__=None, __user__=None, __event_emitter__=None,
                            __chat_id__=None, __message_id__=None) -> str:
        """Extract evenly spaced screenshots (samples) from a video clip as images attached to the chat — e.g. ~10 frames so you can see what the clip contains and create your own version of it. Returns each frame as a markdown image link; describe them from the URLs with your vision, then recreate with generate_image/generate_video."""
        path = await _resolve_upload_path(video_url)

        def _frames():
            import tempfile
            dur = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                  '-of', 'csv=p=0', path], capture_output=True, text=True, timeout=60).stdout.strip()
            try:
                seconds = float(dur)
            except ValueError:
                seconds = 0.0
            n = max(1, min(int(count or 10), 64))
            fps = f'{n / seconds:.6f}' if seconds > 1 else '2'
            outs = []
            for i in range(n):
                fd, out = tempfile.mkstemp(suffix='.jpg')
                os.close(fd)
                ts = f'{(i + 0.5) * seconds / n:.3f}' if seconds > 0 else str(i / 2)
                r = subprocess.run(['ffmpeg', '-y', '-ss', ts, '-i', path, '-frames:v', '1',
                                    '-q:v', '3', out], capture_output=True, timeout=120)
                if r.returncode == 0 and os.path.getsize(out) > 0:
                    with open(out, 'rb') as fh:
                        outs.append(fh.read())
                os.unlink(out)
            return outs

        try:
            frames = await asyncio.to_thread(_frames)
        except Exception as exc:
            return f'sample_frames failed: {exc}'
        if not frames:
            return 'sample_frames extracted no frames — is the input actually a video?'
        from open_webui.models.users import UserModel
        user_model = UserModel(**__user__) if __user__ else None
        urls = []
        for i, data in enumerate(frames):
            url = await _attach_file(__request__, user_model, __chat_id__, __message_id__,
                                     __event_emitter__, data, 'image/jpeg', f'oracle-frame-{i + 1:02d}.jpg', 'image')
            urls.append(f'![frame {i + 1}]({url})')
        return (f'Extracted {len(frames)} sample frames from the clip, attached inline above. '
                'They are also listed here as markdown images:\n' + '\n'.join(urls))

    async def concat_av(self, video_urls: str,
                        __request__=None, __user__=None, __event_emitter__=None,
                        __chat_id__=None, __message_id__=None) -> str:
        """Join several video clips end-to-end into one file (e.g. two mp4s into one). Order follows the given list. Identical clips concatenate losslessly; mixed codecs/sizes are re-encoded to a uniform h264/aac mp4."""
        refs = [r.strip() for r in re.split(r'[,\s]+', video_urls or '') if r.strip()]
        if len(refs) < 2:
            return 'concat_av needs at least two video URLs.'
        try:
            paths = [await _resolve_upload_path(r) for r in refs]
        except Exception as exc:
            return f'concat_av could not resolve inputs: {exc}'

        def _join():
            import tempfile
            infos = []
            for pth in paths:
                r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                                    '-show_entries', 'stream=codec_name,width,height,r_frame_rate',
                                    '-of', 'csv=p=0', pth], capture_output=True, text=True, timeout=60)
                infos.append(r.stdout.strip())
            uniform = len(set(infos)) == 1
            listing = tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False)
            for pth in paths:
                listing.write(f"file '{pth}'\n")
            listing.close()
            out = listing.name + '.mp4'
            if uniform:
                cmd = ['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', listing.name, '-c', 'copy', out]
            else:
                cmd = ['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', listing.name,
                       '-c:v', 'libx264', '-preset', 'fast', '-crf', '20', '-pix_fmt', 'yuv420p',
                       '-c:a', 'aac', '-b:a', '192k', out]
            r = subprocess.run(cmd, capture_output=True, timeout=1800)
            os.unlink(listing.name)
            if r.returncode != 0:
                raise RuntimeError((r.stderr or b'').decode(errors='replace')[-300:])
            with open(out, 'rb') as fh:
                data = fh.read()
            os.unlink(out)
            return data, uniform

        try:
            combined, uniform = await asyncio.to_thread(_join)
        except Exception as exc:
            return f'concat_av failed: {exc}'
        from open_webui.models.users import UserModel
        user_model = UserModel(**__user__) if __user__ else None
        url = await _attach_file(__request__, user_model, __chat_id__, __message_id__, __event_emitter__,
                                 combined, 'video/mp4', 'oracle-concat.mp4', 'video')
        mode = 'lossless stream copy' if uniform else 're-encoded (inputs differed)'
        return (f'Concatenated {len(paths)} clips into one mp4 ({len(combined)} bytes, {mode}). '
                + _inline_media('video', url))

    async def upscale_video(self, video_url: str, scale: int = 2,
                            __request__=None, __user__=None, __event_emitter__=None,
                            __chat_id__=None, __message_id__=None) -> str:
        """Upscale a video clip with the RealESRGAN neural super-resolution model running on the GPU via ComfyUI (scale 2 or 4 of the original resolution). Feed it any mp4/webm (WebUI file URL/id); frames go through x4 RealESRGAN then resize to the requested scale."""
        try:
            data, name = await _resolve_media_bytes(video_url)
        except Exception as exc:
            return f'upscale_video could not read the input: {exc}'
        import tempfile

        def _work():
            # Runs off the event loop: Open WebUI is single-worker, any inline
            # urlopen/poll here would freeze every request for ~10 minutes.
            with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as tf:
                tf.write(data)
                src = tf.name
            try:
                r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                                    '-show_entries', 'stream=width,height', '-of', 'csv=p=0:s=x', src],
                                   capture_output=True, text=True, timeout=60)
                ow, oh = (int(v) for v in r.stdout.strip().split('x')[:2])
                factor = 4 if scale >= 4 else 2
                boundary = 'oracleUpscaleBoundary9x2'
                body = (f'--{boundary}\r\nContent-Disposition: form-data; name="image"; '
                        f'filename="oracle-upscale-src.mp4"\r\nContent-Type: video/mp4\r\n\r\n').encode() + data \
                       + f'\r\n--{boundary}--\r\n'.encode()
                req = urllib.request.Request(COMFYUI + '/upload/image', data=body,
                                             headers={'Content-Type': f'multipart/form-data; boundary={boundary}'})
                with urllib.request.urlopen(req, timeout=300) as r:
                    upname = json.load(r)['name']
                wf = {
                    "1": {"inputs": {"video": upname, "force_rate": 0, "force_size": "Disabled",
                                     "custom_width": ow, "custom_height": oh, "frame_load_cap": 0,
                                     "skip_first_frames": 0, "select_every_nth": 1},
                          "class_type": "VHS_LoadVideo"},
                    "2": {"inputs": {"model_name": "RealESRGAN_x4plus.pth"}, "class_type": "UpscaleModelLoader"},
                    "3": {"inputs": {"upscale_model": ["2", 0], "image": ["1", 0]},
                          "class_type": "ImageUpscaleWithModel"},
                }
                last = "3"
                if factor == 2:
                    wf["5"] = {"inputs": {"image": ["3", 0], "upscale_method": "lanczos", "scale_by": 0.5},
                               "class_type": "ImageScaleBy"}
                    last = "5"
                wf["4"] = {"inputs": {"images": [last, 0], "frame_rate": ["1", 1], "loop_count": 0,
                                      "filename_prefix": "oracle-upscaled", "format": "video/h264-mp4",
                                      "pingpong": False, "save_output": True},
                           "class_type": "VHS_VideoCombine"}
                req = urllib.request.Request(COMFYUI + '/prompt', data=json.dumps({'prompt': wf}).encode(),
                                             headers={'Content-Type': 'application/json'})
                with urllib.request.urlopen(req, timeout=60) as resp:
                    prompt_id = json.load(resp)['prompt_id']
                import time
                out_file, sub = None, ''
                for _ in range(720):
                    time.sleep(10)
                    with urllib.request.urlopen(f'{COMFYUI}/history/{prompt_id}', timeout=30) as resp:
                        history = json.load(resp)
                    if prompt_id in history:
                        entry = history[prompt_id]
                        errs = [m for m in entry.get('messages', []) if m[0] == 'execution_error']
                        if errs:
                            raise RuntimeError(errs[0][1].get('exception_message', 'unknown')[:300])
                        for node_out in entry.get('outputs', {}).values():
                            cand = node_out.get('videos') or node_out.get('gifs') or node_out.get('images') or []
                            if cand:
                                out_file = cand[0]['filename']
                                sub = cand[0].get('subfolder', '')
                        if out_file:
                            break
                if not out_file:
                    raise TimeoutError('upscale job timed out')
                qs = urllib.parse.urlencode({'filename': out_file, 'subfolder': sub, 'type': 'output'})
                with urllib.request.urlopen(f'{COMFYUI}/view?{qs}', timeout=300) as r:
                    combined = r.read()
                return combined, ow, oh, factor
            finally:
                os.unlink(src)

        try:
            with _ComfySlot():
                combined, ow, oh, factor = await asyncio.to_thread(_work)
        except Exception as exc:
            return f'upscale_video failed: {exc}'
        from open_webui.models.users import UserModel
        user_model = UserModel(**__user__) if __user__ else None
        url = await _attach_file(__request__, user_model, __chat_id__, __message_id__, __event_emitter__,
                                 combined, 'video/mp4', f'oracle-upscaled-x{factor}.mp4', 'video')
        return (f'Upscaled {ow}x{oh} → {ow * factor}x{oh * factor} with RealESRGAN x4 '
                f'({len(combined)} bytes). ' + _inline_media('video', url))

    async def sound_effect(self, prompt: str, seconds: float = 5.0,
                           __request__=None, __user__=None, __event_emitter__=None,
                           __chat_id__=None, __message_id__=None) -> str:
        """Generate a sound effect or short ambient audio from a text description with Stable Audio Open on the GPU via ComfyUI — sirens, barking, thunder, rain, engine roars, footsteps, anything describable. Up to ~45 s; attach it anywhere, including under videos with combine_av."""
        seconds = max(1.0, min(float(seconds or 5.0), 45.0))

        def _work():
            import time
            wf = {
                "1": {"inputs": {"ckpt_name": "stable-audio-open-1.0.safetensors"},
                      "class_type": "CheckpointLoaderSimple"},
                "9": {"inputs": {"clip_name": "t5-base.safetensors", "type": "stable_audio",
                                 "device": "default"}, "class_type": "CLIPLoader"},
                "2": {"inputs": {"text": prompt, "clip": ["9", 0]}, "class_type": "CLIPTextEncode"},
                "3": {"inputs": {"text": "low quality, silence, hiss, music", "clip": ["9", 0]},
                      "class_type": "CLIPTextEncode"},
                "4": {"inputs": {"positive": ["2", 0], "negative": ["3", 0],
                                 "seconds_start": 0.0, "seconds_total": seconds},
                      "class_type": "ConditioningStableAudio"},
                "5": {"inputs": {"seconds": seconds, "batch_size": 1}, "class_type": "EmptyLatentAudio"},
                "6": {"inputs": {"model": ["1", 0], "positive": ["4", 0], "negative": ["4", 1],
                                 "latent_image": ["5", 0], "seed": int(time.time()) % 10**9,
                                 "steps": 50, "cfg": 4.98, "sampler_name": "dpmpp_3m_sde_gpu",
                                 "scheduler": "exponential", "denoise": 1.0},
                      "class_type": "KSampler"},
                "7": {"inputs": {"samples": ["6", 0], "vae": ["1", 2]}, "class_type": "VAEDecodeAudio"},
                "8": {"inputs": {"audio": ["7", 0], "filename_prefix": "oracle-sfx", "quality": "320k"},
                      "class_type": "SaveAudioMP3"},
            }
            req = urllib.request.Request(COMFYUI + '/prompt', data=json.dumps({'prompt': wf}).encode(),
                                         headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=60) as resp:
                prompt_id = json.load(resp)['prompt_id']
            out_file = None
            for _ in range(360):
                time.sleep(5)
                with urllib.request.urlopen(f'{COMFYUI}/history/{prompt_id}', timeout=30) as resp:
                    history = json.load(resp)
                if prompt_id in history:
                    entry = history[prompt_id]
                    errs = [m for m in entry.get('messages', []) if m[0] == 'execution_error']
                    if errs:
                        raise RuntimeError(errs[0][1].get('exception_message', 'unknown')[:300])
                    for node_out in entry.get('outputs', {}).values():
                        auds = node_out.get('audio') or node_out.get('gifs') or node_out.get('images') or []
                        if auds:
                            out_file = auds[0]['filename']
                            sub = auds[0].get('subfolder', '')
                    if out_file:
                        break
            if not out_file:
                raise TimeoutError('sound effect job timed out')
            qs = urllib.parse.urlencode({'filename': out_file, 'subfolder': sub, 'type': 'output'})
            with urllib.request.urlopen(f'{COMFYUI}/view?{qs}', timeout=120) as r:
                return r.read()

        try:
            with _ComfySlot():
                audio = await asyncio.to_thread(_work)
        except Exception as exc:
            return f'sound_effect failed: {exc}'
        from open_webui.models.users import UserModel
        user_model = UserModel(**__user__) if __user__ else None
        url = await attach_audio(__request__, user_model, __chat_id__, __message_id__, __event_emitter__,
                                 audio, 'audio/mpeg', '.mp3')
        return (f'Sound effect "{prompt}" generated ({seconds:g}s, {len(audio)} bytes). '
                + _inline_media('audio', url))

    async def generate_video_i2v(self, prompt: str, image_url: str, seconds: float = 5.0,
                                 size: str = '', quality: str = 'fast', audio_url: str = '',
                                 camera_pose: str = 'Static',
                                 __request__=None, __user__=None,
                                 __event_emitter__=None, __chat_id__=None, __message_id__=None) -> str:
        """Image-to-video: the given picture becomes the literal first frame, so the person/scene in it is preserved and animated. ALWAYS use this instead of generate_video whenever a starting image must appear in the video (talking heads, animating photos); plain generate_video runs text-to-video and silently ignores images. image_url: WebUI file URL/id of the image. size: 'WIDTHxHEIGHT' (e.g. 512x352); longer clips (>5s) default to 512x352 to stay fast on VRAM — pair with upscale_video afterwards for crisp output. quality picks the engine: 'fast' = TI2V-5B (~minutes, less stable); 'hq' = Wan2.2-I2V-A14B distilled dual-expert (better clothing/background/eye consistency); 'camera' = Wan2.2-Fun-Control-Camera — camera motion is an explicit Plücker trajectory, so face movement comes purely from the prompt with zero camera drift; set camera_pose to one of Static/Pan Up/Pan Down/Pan Left/Pan Right/Zoom In/Zoom Out/Anti Clockwise (ACW)/ClockWise (CW) for deliberate camerawork (default Static = locked-off framing); 's2v' = Wan2.2-S2V audio-driven lip-sync — the mouth, eyes and head are generated FROM the speech track, true talking-head rendering; audio_url is required (a dub_voice/speak/uploaded wav), seconds is derived from the audio automatically, prompt should describe the scene/delivery not the words. ROUTING DECISION RULE (follow this exactly): (1) The user asks to make someone/SOMETHING SAY or SPEAK specific words, or asks for a dubbed/talking/lip-synced video → quality='s2v'. For a CHARACTER CLONE voice, call dub_voice FIRST with the character's ref_audio_url, then pass its audio file ref as audio_url. AUDIO SOURCE PRIORITY: if an audio file was already created earlier in this chat (dub_voice/speak results, uploads), reuse its file ref directly as audio_url — do NOT re-dub; only call dub_voice when the user explicitly asks for a fresh/generated voice. If no audio ref is given and none exists, generate_video_i2v hands off the most recent audio file it finds or fails gracefully telling you which refs are available — so never fail on missing audio, just call it. Never answer such requests with 'hq', never mux audio onto an 'hq' clip manually anymore — s2v IS the talking-head path. (2) The user asks to animate a photo with controlled framing/camerawork ('animate this photo', 'make a shot from this picture', pan/zoom requests) → quality='camera' with the right camera_pose; default Static unless they ask for a move. (3) Everything else animating an image stays on 'fast'/'hq' as before. Motion control: prompt verbs drive speed and stability — match motion words to the subject's real demeanor. Calm subjects: 'composed, minimal facial movement, small natural lip movements'. Avoid stacking energy words (energetic/expressive/exaggerated/fast mouth movement) — the model overdrives them and the face degenerates into janky flickering chomping; one or two subtle motion cues beat a list of adjectives. Match the seconds param to the length of any audio that will be muxed over the clip (probe the wav first) so playback stays aligned. Calibrated motion recipes by use case — observed failure modes on A14B: (a) energy words (energetic/expressive/exaggerated/fast mouth movement) → hyper chomping, flickering face; (b) 'almost no movement, subtle micro-movements' with speech dubbed on top → mouth frozen completely AND the model substitutes an aggressive head-nod loop for the missing motion; (c) vague single-word motion cues → erratic subject drift. Audio-first ordering for talking heads: call dub_voice FIRST, note the returned clip duration (or estimate ~3.5 words/sec for slowed speech), THEN render the video with seconds set to that duration so they are never parallel guesses. Target a relaxed meme-clip length of ~12s for a short punchline: if F5 delivers faster than that (its speed param often barely slows things), post-process the wav (atempo ~0.68) and use THAT length for the video. Quote the actual spoken words inside the prompt — e.g. 'calm relaxed delivery, lips moving gently in time with the speech, saying slowly: "<the exact dub text>", occasional blink, small natural head movements, body and background still' — the model shapes visemes from the quoted text; without it the mouth flaps generically. If the rendered clip still comes out faster-jawed than the dub, stretch the video stream (setpts) to the dub's length during mux instead of re-rendering. For silent ambience clips keep mouth words out entirely ('subtle life-like micro-movements, occasional blink'). State what moves and what stays still explicitly; never leave motion unqualified."""
        w, h = (704, 480)
        if size and 'x' in size:
            try:
                w, h = (int(v) for v in size.lower().split('x', 1))
            except ValueError:
                pass
        elif seconds > 5:
            w, h = 512, 352
        length = max(9, int(round(seconds * 24 / 4)) * 4 + 1)
        seed = int(time.time()) % 10**9
        neg = 'blurry, low quality, distorted, static'
        q = quality.strip().lower()
        tmp_audio = None
        handoff_note = ''
        # Routing guard: a prompt that QUOTES spoken words is a talking-head job.
        # Prefer handing off an existing audio file; only synthesize a fresh dub when
        # the user explicitly asked for generated voice. Otherwise fail gracefully.
        if q in ('', 'fast', 'hq') and not audio_url and ('“' in prompt or '"' in prompt):
            import re as _re
            m = _re.search(r'"([^"]{3,})"', prompt) or _re.search(r'“([^”]{3,})”', prompt)
            if not m:
                return ('This prompt quotes spoken dialogue but no quoted span was found — '
                        'rerun with quality="s2v": dub the line first (dub_voice) and pass its '
                        'file ref as audio_url.')
            line = m.group(1).strip()
            want_new_voice = _re.search(
                r'(?i)\b(dub|voice-?over|re-?record|tts|sing|read .{0,24}aloud|'
                r'(?:generate|make|record) .{0,24}(?:audio|voice))\b', prompt)
            latest = _recent_uploads_audio()
            if latest and not want_new_voice:
                audio_url = latest
                handoff_note = (f' Lip-synced onto the most recent audio file already in this WebUI '
                                f'instance: {os.path.basename(latest)}. If that is the wrong take, '
                                f'rerun with the correct file ref as audio_url.')
                q = 's2v'
            elif not want_new_voice:
                import glob as _glob
                seen = sorted(_glob.glob('.oracle/webui-data/uploads/*.wav')
                              + _glob.glob('.oracle/webui-data/uploads/*.m4a'))[-5:]
                listing = '; '.join(os.path.basename(p) for p in seen) or 'none found'
                return ('No audio file to hand off and no explicit request to generate a voice. '
                        f'Recent audio files available: {listing}. Rerun with quality="s2v" and one '
                        'of these as audio_url, or explicitly ask for a generated/dubbed voice.')
            else:
                dub_result = await self.dub_voice(line, __request__=__request__, __user__=__user__,
                                                  __event_emitter__=__event_emitter__,
                                                  __chat_id__=__chat_id__, __message_id__=__message_id__)
                um = _re.search(r'\((/api/v1/files/[^)]+/content)\)', dub_result) or _re.search(r'\((https?://[^)]+)\)', dub_result)
                if not um:
                    return f'Talking-head routing failed while auto-dubbing the line ({dub_result[:200]}). Retry.'
                audio_url = um.group(1)
                handoff_note = ' Freshly dubbed by dub_voice (generic voice).'
                q = 's2v'
        if q == 'camera':
            w = max(16, (w // 16) * 16); h = max(16, (h // 16) * 16)
            poses = {'static': 'Static', 'pan up': 'Pan Up', 'pan down': 'Pan Down',
                     'pan left': 'Pan Left', 'pan right': 'Pan Right', 'zoom in': 'Zoom In',
                     'zoom out': 'Zoom Out', 'acw': 'Anti Clockwise (ACW)', 'cw': 'ClockWise (CW)'}
            pose = poses.get(camera_pose.strip().lower(), camera_pose if camera_pose in poses.values() else 'Static')
            ctx_len = min(length, 81)
            wf = {
                "1": {"inputs": {"unet_name": "Wan2.2-Fun-A14B-Control-Camera-HighNoise-Q3_K_M.gguf",
                                 "weight_dtype": "default"}, "class_type": "UnetLoaderGGUF"},
                "2": {"inputs": {"shift": 8.0, "model": ["1", 0]}, "class_type": "ModelSamplingSD3"},
                "3": {"inputs": {"unet_name": "Wan2.2-Fun-A14B-Control-Camera-LowNoise-Q3_K_M.gguf",
                                 "weight_dtype": "default"}, "class_type": "UnetLoaderGGUF"},
                "4": {"inputs": {"shift": 8.0, "model": ["3", 0]}, "class_type": "ModelSamplingSD3"},
                "5": {"inputs": {"clip_name": "umt5-xxl-wan.gguf", "type": "wan"}, "class_type": "CLIPLoaderGGUF"},
                "6": {"inputs": {"vae_name": "wan_2.1_vae.safetensors"}, "class_type": "VAELoader"},
                "7": {"inputs": {"image": "input_reference"}, "class_type": "LoadImage"},
                "8": {"inputs": {"clip_name": "clip_vision_h.safetensors"}, "class_type": "CLIPVisionLoader"},
                "9": {"inputs": {"clip_vision": ["8", 0], "image": ["7", 0], "crop": "center"},
                      "class_type": "CLIPVisionEncode"},
                "10": {"inputs": {"camera_pose": pose, "width": w, "height": h, "length": length,
                                  "speed": 0.3}, "class_type": "WanCameraEmbedding"},
                "11": {"inputs": {"positive": ["13", 0], "negative": ["14", 0], "vae": ["6", 0],
                                  "width": w, "height": h, "length": length, "batch_size": 1,
                                  "clip_vision_output": ["9", 0], "start_image": ["7", 0],
                                  "camera_conditions": ["10", 0]}, "class_type": "WanCameraImageToVideo"},
                "13": {"inputs": {"text": prompt, "clip": ["5", 0]}, "class_type": "CLIPTextEncode"},
                "14": {"inputs": {"text": neg + ', 色调艳丽，过曝，字幕，整体发灰，最差质量，低质量，JPEG压缩残留，畸形的，毁容的，形态畸形的肢体',
                                  "clip": ["5", 0]}, "class_type": "CLIPTextEncode"},
                "16": {"inputs": {"model": ["2", 0], "context_length": ctx_len, "context_overlap": 30,
                                  "context_schedule": "standard_uniform", "fuse_method": "pyramid",
                                  "freenoise": True, "retain_first_frame": True, "context_stride": 1,
                                  "closed_loop": False, "split_conds_to_windows": False},
                       "class_type": "WanContextWindowsManual"},
                "17": {"inputs": {"model": ["4", 0], "context_length": ctx_len, "context_overlap": 30,
                                  "context_schedule": "standard_uniform", "fuse_method": "pyramid",
                                  "freenoise": True, "retain_first_frame": True, "context_stride": 1,
                                  "closed_loop": False, "split_conds_to_windows": False},
                       "class_type": "WanContextWindowsManual"},
                "19": {"inputs": {"model": ["16", 0], "positive": ["11", 0], "negative": ["11", 1],
                                  "latent_image": ["11", 2], "noise_seed": seed, "steps": 10,
                                  "start_at_step": 0, "end_at_step": 6,
                                  "return_with_leftover_noise": "enable", "add_noise": "enable",
                                  "cfg": 6.0, "sampler_name": "uni_pc", "scheduler": "simple",
                                  "denoise": 1.0}, "class_type": "KSamplerAdvanced"},
                "15": {"inputs": {"model": ["17", 0], "positive": ["11", 0], "negative": ["11", 1],
                                  "latent_image": ["19", 0], "noise_seed": seed + 7, "steps": 10,
                                  "start_at_step": 6, "end_at_step": 10,
                                  "return_with_leftover_noise": "disable", "add_noise": "disable",
                                  "cfg": 6.0, "sampler_name": "uni_pc", "scheduler": "simple",
                                  "denoise": 1.0}, "class_type": "KSamplerAdvanced"},
                "20": {"inputs": {"samples": ["15", 0], "vae": ["6", 0], "tile_size": 512,
                                  "overlap": 64, "temporal_size": 64, "temporal_overlap": 8},
                       "class_type": "VAEDecodeTiled"},
                "21": {"inputs": {"fps": 24, "images": ["20", 0]}, "class_type": "CreateVideo"},
                "22": {"inputs": {"filename_prefix": "oracle-i2v-camera", "format": "auto",
                                  "codec": "auto", "video": ["21", 0]}, "class_type": "SaveVideo"},
            }
        elif q == 's2v':
            if not audio_url:
                latest = _recent_uploads_audio()
                if latest:
                    audio_url = latest
                    handoff_note = (f' Lip-synced onto the most recent audio file already in this WebUI '
                                    f'instance: {os.path.basename(latest)}. If that is the wrong take, '
                                    f'rerun with the correct file ref as audio_url.')
                else:
                    import glob as _glob
                    seen = sorted(_glob.glob('.oracle/webui-data/uploads/*.wav')
                                  + _glob.glob('.oracle/webui-data/uploads/*.m4a'))[-5:]
                    listing = '; '.join(os.path.basename(p) for p in seen) or 'none found'
                    return ('quality=s2v needs audio and none was provided. Recent audio files '
                            f'available: {listing}. Pass one of these refs as audio_url, call dub_voice '
                            'first and use its file ref, or explicitly ask for a generated voice.')
            audio_data, audio_name = await _resolve_media_bytes(audio_url)
            import tempfile
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tf:
                tf.write(audio_data)
                tmp_audio = tf.name
            try:
                dur = float(subprocess.run(
                    ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', tmp_audio],
                    capture_output=True, text=True, check=True).stdout.strip())
            except Exception:
                dur = seconds
            finally:
                pass
            # S2V recipe (validated): 16fps, 0.25s silence pad eats the settling glitch,
            # clip runs to audio end + small tail; chunked windows + tiled decode cap RAM.
            length = max(24, int(-(-(dur + 0.33) * 16 // 4)) * 4)
            w = max(16, (w // 16) * 16); h = max(16, (h // 16) * 16)
            s2v_neg = ('blurry, low quality, distorted face, deformed mouth, extra fingers, frozen face, '
                       'static, subtitles, watermark, text, cartoon, video game render, CGI look, smiling, '
                       'grinning, laughing')
            wf = {
                "1": {"inputs": {"unet_name": "Wan2.2-S2V-14B-Q3_K_M.gguf", "weight_dtype": "default"},
                      "class_type": "UnetLoaderGGUF"},
                "2": {"inputs": {"clip_name": "umt5-xxl-wan.gguf", "type": "wan"}, "class_type": "CLIPLoaderGGUF"},
                "3": {"inputs": {"vae_name": "wan_2.1_vae.safetensors"}, "class_type": "VAELoader"},
                "4": {"inputs": {"text": prompt + ', natural controlled lip movement, subtle realistic micro-expressions, natural blinking, small steady head movement, film look',
                                 "clip": ["2", 0]}, "class_type": "CLIPTextEncode"},
                "5": {"inputs": {"text": s2v_neg, "clip": ["2", 0]}, "class_type": "CLIPTextEncode"},
                "6": {"inputs": {"audio_encoder_name": "wav2vec2_large_english_fp16.safetensors"},
                      "class_type": "AudioEncoderLoader"},
                "7": {"inputs": {"audio": "input_reference"}, "class_type": "LoadAudio"},
                "8": {"inputs": {"audio_encoder": ["6", 0], "audio": ["7", 0]}, "class_type": "AudioEncoderEncode"},
                "9": {"inputs": {"image": "input_reference"}, "class_type": "LoadImage"},
                "10": {"inputs": {"model": ["1", 0], "shift": 8.0}, "class_type": "ModelSamplingSD3"},
                "11": {"inputs": {"positive": ["4", 0], "negative": ["5", 0], "vae": ["3", 0],
                                  "width": w, "height": h, "length": length, "batch_size": 1,
                                  "audio_encoder_output": ["8", 0], "ref_image": ["9", 0]},
                       "class_type": "WanSoundImageToVideo"},
                "12": {"inputs": {"model": ["10", 0], "positive": ["11", 0], "negative": ["11", 1],
                                  "latent_image": ["11", 2], "seed": seed, "steps": 20, "cfg": 4.5,
                                  "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0},
                       "class_type": "KSampler"},
                "14": {"inputs": {"samples": ["12", 0], "vae": ["3", 0], "tile_size": 512,
                                  "overlap": 64, "temporal_size": 64, "temporal_overlap": 8},
                       "class_type": "VAEDecodeTiled"},
                "15": {"inputs": {"fps": 16, "images": ["14", 0], "audio": ["7", 0]},
                       "class_type": "CreateVideo"},
                "16": {"inputs": {"filename_prefix": "oracle-i2v-s2v", "format": "mp4",
                                  "codec": "h264", "video": ["15", 0]}, "class_type": "SaveVideo"},
            }
            # pad the line with 0.25s of silence at the head (settling-glitch eater)
            padded = tmp_audio + '.pad.wav'
            subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', tmp_audio,
                            '-af', 'adelay=250:all=1', '-ar', '16000', '-ac', '1', padded], check=True)
            os.replace(padded, tmp_audio)
        elif q == 'hq':
            wf = {
                "1": {"inputs": {"unet_name": "wan2.2_i2v_A14b_high_noise_lightx2v_4step-Q4_K_M.gguf",
                                 "weight_dtype": "default"}, "class_type": "UnetLoaderGGUF"},
                "2": {"inputs": {"shift": 5.0, "model": ["1", 0]}, "class_type": "ModelSamplingSD3"},
                "3": {"inputs": {"unet_name": "wan2.2_i2v_A14b_low_noise_lightx2v_4step-Q4_K_M.gguf",
                                 "weight_dtype": "default"}, "class_type": "UnetLoaderGGUF"},
                "4": {"inputs": {"shift": 5.0, "model": ["3", 0]}, "class_type": "ModelSamplingSD3"},
                "5": {"inputs": {"clip_name": "umt5-xxl-wan.gguf", "type": "wan"}, "class_type": "CLIPLoaderGGUF"},
                "6": {"inputs": {"image": "input_reference"}, "class_type": "LoadImage"},
                "7": {"inputs": {"text": prompt, "clip": ["5", 0]}, "class_type": "CLIPTextEncode"},
                "8": {"inputs": {"text": neg, "clip": ["5", 0]}, "class_type": "CLIPTextEncode"},
                "9": {"inputs": {"vae_name": "wan_2.1_vae.safetensors"}, "class_type": "VAELoader"},
                # Chunked context windows: long clips sample in overlapping
                # temporal windows instead of one giant attention pass, capping
                # RAM regardless of duration. retain_first_frame anchors the
                # start image in every window so identity doesn't drift.
                "16": {"inputs": {"model": ["2", 0], "context_length": min(length, 81),
                                  "context_overlap": 30, "context_schedule": "standard_uniform",
                                  "fuse_method": "pyramid", "freenoise": True,
                                  "retain_first_frame": True, "context_stride": 1,
                                  "closed_loop": False, "split_conds_to_windows": False},
                             "class_type": "WanContextWindowsManual"},
                "17": {"inputs": {"model": ["4", 0], "context_length": min(length, 81),
                                  "context_overlap": 30, "context_schedule": "standard_uniform",
                                  "fuse_method": "pyramid", "freenoise": True,
                                  "retain_first_frame": True, "context_stride": 1,
                                  "closed_loop": False, "split_conds_to_windows": False},
                             "class_type": "WanContextWindowsManual"},
                "10": {"inputs": {"positive": ["7", 0], "negative": ["8", 0], "vae": ["9", 0],
                                  "width": w, "height": h, "length": length, "batch_size": 1,
                                  "start_image": ["6", 0]}, "class_type": "WanImageToVideo"},
                "11": {"inputs": {"model": ["16", 0], "positive": ["10", 0], "negative": ["10", 1],
                                  "latent_image": ["10", 2], "seed": 0, "steps": 4, "cfg": 1.0,
                                  "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0,
                                  "add_noise": "enable", "noise_seed": seed, "start_at_step": 0,
                                  "end_at_step": 2, "return_with_leftover_noise": "enable"},
                       "class_type": "KSamplerAdvanced"},
                "12": {"inputs": {"model": ["17", 0], "positive": ["10", 0], "negative": ["10", 1],
                                  "latent_image": ["11", 0], "seed": 0, "steps": 4, "cfg": 1.0,
                                  "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0,
                                  "add_noise": "disable", "noise_seed": seed, "start_at_step": 2,
                                  "end_at_step": 4, "return_with_leftover_noise": "disable"},
                       "class_type": "KSamplerAdvanced"},
                "13": {"inputs": {"samples": ["12", 0], "vae": ["9", 0], "tile_size": 512,
                                  "overlap": 64, "temporal_size": 64, "temporal_overlap": 8},
                   "class_type": "VAEDecodeTiled"},
                "14": {"inputs": {"fps": 24, "images": ["13", 0]}, "class_type": "CreateVideo"},
                "15": {"inputs": {"filename_prefix": "oracle-i2v-hq", "format": "auto", "codec": "auto",
                                  "video": ["14", 0]}, "class_type": "SaveVideo"},
            }
        else:
            wf = {
            "1": {"inputs": {"unet_name": "wan2.2_ti2v_5B_fp16.safetensors", "weight_dtype": "default"},
                  "class_type": "UNETLoader"},
            "2": {"inputs": {"clip_name": "umt5-xxl-wan.gguf", "type": "wan"}, "class_type": "CLIPLoaderGGUF"},
            "3": {"inputs": {"vae_name": "wan2.2-vae.safetensors"}, "class_type": "VAELoader"},
            "4": {"inputs": {"image": "input_reference"}, "class_type": "LoadImage"},
            "5": {"inputs": {"text": prompt, "clip": ["2", 0]}, "class_type": "CLIPTextEncode"},
            "6": {"inputs": {"text": "blurry, low quality, distorted, static", "clip": ["2", 0]},
                  "class_type": "CLIPTextEncode"},
            "7": {"inputs": {"vae": ["3", 0], "width": w, "height": h,
                             "length": max(9, int(round(seconds * 24 / 4)) * 4 + 1), "batch_size": 1,
                             "start_image": ["4", 0]}, "class_type": "Wan22ImageToVideoLatent"},
            "8": {"inputs": {"shift": 5.0, "model": ["1", 0]}, "class_type": "ModelSamplingSD3"},
            "16": {"inputs": {"model": ["8", 0],
                              "context_length": min(max(9, int(round(seconds * 24 / 4)) * 4 + 1), 81),
                              "context_overlap": 30, "context_schedule": "standard_uniform",
                              "fuse_method": "pyramid", "freenoise": True,
                              "retain_first_frame": True, "context_stride": 1,
                              "closed_loop": False, "split_conds_to_windows": False},
                         "class_type": "WanContextWindowsManual"},
            "9": {"inputs": {"model": ["16", 0], "positive": ["5", 0], "negative": ["6", 0],
                             "latent_image": ["7", 0], "seed": int(time.time()) % 10**9, "steps": 25,
                             "cfg": 5.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0},
                  "class_type": "KSampler"},
            "10": {"inputs": {"samples": ["9", 0], "vae": ["3", 0], "tile_size": 512,
                               "overlap": 64, "temporal_size": 64, "temporal_overlap": 8},
                    "class_type": "VAEDecodeTiled"},
            "11": {"inputs": {"fps": 24, "images": ["10", 0]}, "class_type": "CreateVideo"},
            "12": {"inputs": {"filename_prefix": "oracle-i2v", "format": "auto", "codec": "auto",
                              "video": ["11", 0]}, "class_type": "SaveVideo"},
        }

        def _work(data, audio_path=None):
            import io as _io
            import mimetypes
            ext = mimetypes.guess_extension(mimetypes.guess_type(name)[0] or 'image/png') or '.png'
            boundary = 'oraclei2v'
            body = _io.BytesIO()
            body.write(('--%s\r\nContent-Disposition: form-data; name="image"; filename="ref%s"\r\n'
                        'Content-Type: image/png\r\n\r\n' % (boundary, ext)).encode())
            body.write(data)
            body.write(('\r\n--%s--\r\n' % boundary).encode())
            req = urllib.request.Request(COMFYUI + '/upload/image', data=body.getvalue(),
                                         headers={'Content-Type': 'multipart/form-data; boundary=' + boundary})
            with urllib.request.urlopen(req, timeout=120) as r:
                upname = json.load(r)['name']
            if not data or data[:4] not in (b'\x89PNG', b'\xff\xd8\xff') and not data.lstrip()[:1] == b'<':
                raise RuntimeError(f'source image payload corrupt ({len(data)} bytes); re-upload the image for a fresh file id')
            li = next(nid for nid, n in wf.items() if n.get('class_type') == 'LoadImage')
            wf[li]['inputs']['image'] = upname
            la = [nid for nid, n in wf.items() if n.get('class_type') == 'LoadAudio']
            if la and audio_path:
                abody = _io.BytesIO()
                with open(audio_path, 'rb') as af:
                    wav = af.read()
                abody.write(('--%s\r\nContent-Disposition: form-data; name="image"; filename="line.wav"\r\n'
                             'Content-Type: audio/wav\r\n\r\n' % boundary).encode())
                abody.write(wav + ('\r\n--%s--\r\n' % boundary).encode())
                areq = urllib.request.Request(COMFYUI + '/upload/image', data=abody.getvalue(),
                                              headers={'Content-Type': 'multipart/form-data; boundary=' + boundary})
                with urllib.request.urlopen(areq, timeout=120) as r:
                    wf[la[0]]['inputs']['audio'] = json.load(r)['name']
            req = urllib.request.Request(COMFYUI + '/prompt',
                                         data=json.dumps({'prompt': wf}).encode(),
                                         headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=60) as r:
                pid = json.load(r)['prompt_id']
            deadline = time.time() + 7200
            out_file = sub = ''
            while time.time() < deadline:
                time.sleep(5)
                with urllib.request.urlopen(f'{COMFYUI}/history/{pid}', timeout=30) as r:
                    entry = json.load(r).get(pid)
                if not entry:
                    continue
                status = entry.get('status', {})
                if status.get('status_str') == 'error':
                    errs = [m[1] for m in status.get('messages', []) if m[0] == 'execution_error']
                    raise RuntimeError(errs[0].get('exception_message', 'unknown')[:300])
                for node_out in entry.get('outputs', {}).values():
                    vids = node_out.get('images') or node_out.get('videos') or node_out.get('gifs') or []
                    if vids:
                        out_file, sub = vids[0]['filename'], vids[0].get('subfolder', '')
                if out_file:
                    break
            if not out_file:
                raise TimeoutError(
                    f'still rendering after 2h (no failure seen); retrieve the result later '
                    f'with check_render("{pid}")')
            qs = urllib.parse.urlencode({'filename': out_file, 'subfolder': sub, 'type': 'output'})
            with urllib.request.urlopen(f'{COMFYUI}/view?{qs}', timeout=120) as r:
                return r.read()

        try:
            data, name = await _resolve_media_bytes(image_url)
            with _ComfySlot():
                video = await asyncio.to_thread(_work, data, tmp_audio)
        except Exception as exc:
            return f'generate_video_i2v failed: {exc}'
        finally:
            if tmp_audio:
                try:
                    os.unlink(tmp_audio)
                except OSError:
                    pass
        from open_webui.models.users import UserModel
        user_model = UserModel(**__user__) if __user__ else None
        url = await _attach_video(__request__, user_model, __chat_id__, __message_id__, __event_emitter__,
                                  video, 'oracle-i2v.mp4')
        return (f'Animated the image into a {seconds:g}s clip ({quality} quality); first frame is your picture. '
                + handoff_note
                + 'For further processing (combine_av etc.) use exactly this file ref: ' + url)
