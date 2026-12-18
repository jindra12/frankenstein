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

