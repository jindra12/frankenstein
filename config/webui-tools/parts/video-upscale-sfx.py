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

