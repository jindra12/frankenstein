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


