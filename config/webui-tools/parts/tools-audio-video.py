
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

