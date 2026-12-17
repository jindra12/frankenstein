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
