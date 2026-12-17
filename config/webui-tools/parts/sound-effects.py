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

