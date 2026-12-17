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


