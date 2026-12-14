"""
title: Oracle Models
description: Chat with all Oracle models and run specialists (translate, research, tts, dubbing, music, svg).
version: 1.4.3
"""

import asyncio
import base64
import json
import os
import re
import subprocess
import urllib.request

ROUTER = 'http://127.0.0.1:10110/v1'
YUE_SERVER = 'http://127.0.0.1:8087'
COMFYUI = 'http://127.0.0.1:8188'
TTS_SERVER = 'http://127.0.0.1:8086'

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
                'Valid ids: qwen4, inkling, flash-next, hy-mt2, mirothinker, minicpm5, nanbeige, gemma4, paddleocr, molmo3, unlimited-svg.')
    return msg.get('content') or msg.get('reasoning_content', '')


async def chat(model: str, prompt: str) -> str:
    return await asyncio.to_thread(_chat_sync, model, prompt)


def _run(cmd: list[str], env_extra: dict[str, str] | None = None, timeout: int = 1800) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env.update(env_extra or {})
    return subprocess.run(cmd, capture_output=True, text=False, timeout=timeout, env=env)


async def attach_audio(request, user_model, chat_id, message_id, emitter, audio_bytes: bytes, content_type: str, filename_ext: str):
    """Register generated audio as a WebUI file and attach it to the current chat message."""
    from open_webui.utils.files import upload_audio
    from open_webui.models.chats import Chats
    from open_webui.utils.chat_id import is_saved_chat_id

    metadata = {'chat_id': chat_id, 'message_id': message_id} if chat_id and message_id else {}
    url = await upload_audio(request, audio_bytes, content_type, metadata, user_model)
    files = [{'type': 'audio', 'url': url, 'name': f'oracle-audio{filename_ext}'}]
    if is_saved_chat_id(chat_id) and message_id:
        db_files = await Chats.add_message_files_by_id_and_message_id(chat_id, message_id, files)
        if db_files is not None:
            files = db_files
    if emitter and files:
        await emitter({'type': 'chat:message:files', 'data': {'files': files}})
    return url


class Tools:
    async def list_models(self) -> str:
        """List every model with what it is, does and where it runs."""
        resp = await asyncio.to_thread(urllib.request.urlopen, ROUTER + '/models', timeout=30)
        names = ', '.join(m['id'] for m in json.load(resp)['data'])
        return (
            'qwen4: 35B MoE coding/reasoning LLM on GPU — main chat assistant. '
            'inkling: Mini-Unbound reasoning/vision LLM on GPU — reviews, image understanding. '
            'flash-next: Qwen Flash Next heavyweight reasoning on GPU. '
            'hy-mt2: 30B translation model on CPU. '
            'mirothinker: deep-research reasoning model on CPU. '
            'minicpm5/nanbeige/gemma4: smaller general LLMs on CPU. '
            'paddleocr: document OCR/extract on CPU. molmo3: geometry, depth, grounding on CPU. '
            'unlimited-svg: draws editable SVG images on CPU (use draw_svg).\n'
            'Media generation: for raster images use the built-in generate_image tool; for video the built-in '
            'generate_video tool; speak() produces speech audio, dub_voice() dubs/clones a voice (OmniVoice), '
            'compose_music() produces songs (YuE2), draw_svg() only for vector SVG art. '
            'Attached audio/images/videos render in chat automatically.\n' + names)

    async def chat_model(self, model: str, prompt: str) -> str:
        """Delegate a prompt to another Oracle model. Valid model ids exactly: qwen4, inkling, flash-next, hy-mt2, mirothinker, minicpm5, nanbeige, gemma4, paddleocr, molmo3, unlimited-svg. Never invent ids or combine them with slashes. Only delegate when the task truly needs that specialist (translation=hy-mt2, deep research=mirothinker, vision/review=inkling); answer simple requests yourself."""
        return await chat(model, prompt)

    async def songe(self, command: str) -> str:
        """Songe learning: sleep (train now), status or undo."""
        r = await asyncio.to_thread(
            _run, ['/home/jan/.local/bin/songe', command],
            {'HOME': '/home/jan', 'PATH': '/home/jan/.local/bin:/usr/bin:/bin'}, 120)
        return (r.stdout or b'').decode(errors='replace') or (r.stderr or b'').decode(errors='replace')

    async def run_specialist(self, task: str, text: str) -> str:
        """Run a CPU/GPU specialist over HTTP: translate (hy-mt2) or research (mirothinker). Use speak/compose_music/draw_svg for media."""
        if task == 'translate':
            return await chat('hy-mt2', text)
        if task == 'research':
            return await chat('mirothinker', text)
        return f'Unknown specialist task: {task}. Use translate, research, speak, dub_voice, compose_music or draw_svg.'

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
        return f'Speech generated and attached to the chat ({len(audio)} bytes, {url}). The user can play it inline.'

    async def dub_voice(self, text: str, voice: str = '', ref_audio_url: str = '',
                        ref_text: str = '', __request__=None, __user__=None, __event_emitter__=None,
                        __chat_id__=None, __message_id__=None) -> str:
        """Dub/voice-over text in a chosen or cloned voice with OmniVoice and attach it as playable audio. voice: comma-separated style items from the speak() instruct vocabulary (e.g. 'female, british accent'). ref_audio_url: URL of a reference speech clip to clone that exact voice (dubbing); ref_text: transcript of the reference clip (improves cloning)."""
        body = json.dumps({'text': text, 'instruct': voice or None,
                           'ref_audio_url': ref_audio_url or None, 'ref_text': ref_text or None}).encode()
        req = urllib.request.Request(TTS_SERVER + '/tts', data=body,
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
            if voice and not ref_audio_url:
                body2 = json.dumps({'text': text, 'instruct': None,
                                    'ref_audio_url': None, 'ref_text': None}).encode()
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
        url = await attach_audio(__request__, user_model, __chat_id__, __message_id__, __event_emitter__,
                                 audio, 'audio/wav', '.wav')
        mode = 'cloned from the reference clip' if ref_audio_url else ('designed voice: ' + voice if voice else 'auto voice; requested style unsupported by OmniVoice')
        return f'Dubbed speech generated ({mode}; {len(audio)} bytes, {url}) and attached to the chat. Tell the user in one short sentence that the audio is attached.'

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
        return f'Music track generated and attached to the chat ({len(audio)} bytes, {url}). The user can play it inline.'