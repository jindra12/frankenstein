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

