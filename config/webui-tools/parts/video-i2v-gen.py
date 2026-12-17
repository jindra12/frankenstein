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