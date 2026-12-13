# Media generation in WebUI — diagnosis & implementation (2026-12-13)

Investigation of why FLUX image generation, video generation from chat, and
media display in the WebUI chat failed. Evidence-based diagnosis; **Option A
(native ComfyUI integration) was owner-approved and is now IMPLEMENTED and
VALIDATED end-to-end** — see "Implementation status" below.

## Implementation status (2026-12-13, completed)

The owner approved **Option 1/Option A: Native ComfyUI Integration**. What
was deployed and verified:

### Services & infrastructure
- **ComfyUI 0.48.0** runs as a persistent user-level systemd service
  (`oracle-comfyui.service`), loopback-only on port 8188, auto-start enabled.
- Runs on the pinned torch-ROCM runtime (`.oracle/runtimes/torch-2.12.0-rocm7.14.0`,
  Python 3.14.4, torch 2.12.0+rocm7.14.0) via `scripts/run-comfyui.sh`.
- **ComfyUI-GGUF custom node** (city96, pinned commit `6ea2651`) installed for
  GGUF model support; required packages (`gguf`, `protobuf`) added additively to
  the runtime without disturbing existing pinned packages.
- WebUI container uses host networking and reaches ComfyUI at
  `http://localhost:8188` — connectivity verified.

### Models configured
- **Image generation (FLUX-3):**
  - Diffusion model: `FLUX-3-Image-Klein-Q8_0.gguf` (GGUF, via UnetLoaderGGUF)
  - Text encoder: `qwen3vl_4b_int8_convrot.safetensors` (safetensors format —
    see compatibility note below), loaded with CLIPLoader type `flux3`
  - VAE: `ae.safetensors`
- **Video generation (Wan2.2 TI2V 5B):**
  - Model: `wan2.2_ti2v_5B_fp16.safetensors` (safetensors — GGUF quantized
    variants had architecture mismatch, see compatibility notes)
  - Text encoder: `umt5-xxl-wan.gguf` (via CLIPLoaderGGUF, type `wan`)
  - VAE: `wan2.2-vae.safetensors`

### WebUI configuration
- Image & video generation enabled (`image_generation.enable=true`,
  `video_generation.enable=true`).
- ComfyUI connections registered for both images and videos with validated
  workflows and node mappings (model/prompt/size/steps injection).
- Configured idempotently via `scripts/configure-webui-media.py` with backups.

### End-to-end validation (evidence in benchmarks/)
- ✅ **Image generation via WebUI API**: generated a valid 679KB PNG through
  the WebUI images endpoint using the FLUX-3 ComfyUI connection.
- ✅ **Video generation via WebUI API**: generated a valid 533KB MP4 (2s video)
  through the WebUI videos endpoint using the Wan2.2 ComfyUI connection.
- Both files retrieved successfully with correct content types.
- Full validation record: `benchmarks/2026-12-13-webui-media-generation-validation.json`.

### Compatibility notes (learned limitations)
1. **GGUF text encoders are incompatible with CLIPLoaderGGUF for `flux3` type**:
   ComfyUI-GGUF loads Qwen3-VL GGUF as plain Qwen3-4B, causing shape errors
   (2560 vs 20480 dimensions). FLUX-3 Klein requires safetensors-format text
   encoders (`qwen3vl_4b_*` from Comfy-Org repositories) loaded with the core
   CLIPLoader node. This is a documented upstream limitation.
2. **Wan2.2 GGUF quantized models** (wan-q4ks.gguf) had architecture mismatch
   errors when loaded via UnetLoaderGGUF (patch_embedding shape conflicts). The
   official fp16 safetensors release from Comfy-Org/Wan-2.2 works correctly.
3. **GPU resources**: The system has 106GB total VRAM (shared APU memory) with
   ample headroom. ComfyUI uses dynamic VRAM loading with offloading; baseline
   service memory ~1GB, scaling with active model loads.

### Original diagnosis (preserved below)

## What was tested

A real browser conversation was driven through the production WebUI at
`https://oracle-prague.tail07fa76.ts.net/` using Playwright with owner
authentication, sending:

1. "Please generate an image of a red cube on a white background using our
   FLUX image model."
2. "Now please create a short video of a bouncing blue ball using our Wan2.2
   video model."

Both requests failed to produce media. The assistant's own responses confirm
the capabilities are not reachable from chat, and one attempted workaround
(`manage_automation` embedding a `call_tool("chat_model.run_specialist", ...)`)
failed validation with "create needs name and action". See
[benchmarks evidence](../benchmarks/2026-12-13-media-generation-diagnosis.json).

## Root causes (layered)

### 1. Native image/video generation is disabled at every gate

Open WebUI's built-in `generate_image` / `generate_video` tools require ALL of:

- Global admin settings: `image_generation.enable=false`,
  `images.edit.enable=false`, `video_generation.enable=false`.
- Configured backends ("connections"): `images.connections=[]`, no video
  connections configured. No image/video server processes are running
  (ports 8188, 10128, 10129 all closed; no ComfyUI/sd-server services exist).
- Feature enablement for models: `models.default_metadata` has
  `defaultFeatureIds=["web_search"]` only. Message metadata confirms
  `"features": {"image_generation": false, "video_generation": false}`.
- User permissions: `video_generation: false` for the owner account
  (image_generation permission is true but moot while globally disabled).

### 2. The oracle_models custom tool was not part of these conversations

The chat request's resolved tool set (`tool_ids`) contained only the MCP
servers (oracle-git, oracle-browser) plus built-in features. Custom function
tools such as `oracle_models` are attached per-model/per-chat via tool
selection or `models.default_metadata.toolIds`, which currently lists only
the MCP servers. The model therefore had no `chat_model`/`run_specialist`
functions available — its memories referencing them come from earlier
sessions where tools were explicitly selected.

### 3. Even when exposed, run_specialist cannot run media specialists in Docker

The WebUI backend runs in the `oracle-open-webui` container (host networking,
only `webui-data:/app/backend/data` mounted). Verified inside the container:

- HTTP calls to host services work (e.g. `127.0.0.1:10110/v1/models` responds),
  so `chat_model` and `songe`-style HTTP paths are viable.
- Host filesystem/binary paths do NOT exist inside the container:
  `/home/jan/frankenstein/scripts/specialist-chat.sh`, the sd-cli binary,
  OmniVoice runtime and songe are unreachable (`FileNotFoundError`).
  Consequently video/TTS/music specialists cannot execute as currently
  implemented.

Additionally, the tool's description references a "generate_image tool" that
does not exist in this deployment (the native one is gated off), which
misleads the model into failed workarounds.

### 4. Media display

WebUI displays generated images/videos inline automatically when they are
produced through its native generation features. No display defect exists —
nothing was ever generated or attached, so there was nothing to render. Past
`generated-image.*` file records belong to a since-deleted chat.

## Backend capability status (for fix planning)

- ComfyUI 0.48.0 runs successfully on the pinned torch-ROCM runtime
  (`scripts/run-comfyui.sh`, loopback port 8188) with FLUX models available
  via symlinked directories — but no persistent service exists and no
  workflows are configured. Port 8188 is currently free.
- sd-server (stable-diffusion.cpp, `scripts/run-flux3-server.sh`) exposes an
  OpenAI-compatible `/v1/images/generations` API; default port 10128. It is
  not currently running. Note: a previously observed proxy entry expects
  port 10129 — any service wiring must respect the pinned configuration
  (llama-swap config changes are forbidden without explicit owner approval).
- WebUI natively supports ComfyUI as an image AND video connection type
  (`IMAGE_CONNECTION_TYPES=('openai','gemini','comfyui','automatic1111')`,
  `VIDEO_CONNECTION_TYPES=('openai','comfyui')`), including workflow-based
  generation. This is the maintained integration path — no custom gateway.

## Proposed fix options (require owner approval)

### Option A — Native WebUI media connections (recommended)

Use WebUI's built-in Images & Videos settings:

1. Decide which backend serves images: ComfyUI (workflow-based, supports
   FLUX and future models) or sd-server (OpenAI-compatible image API).
2. Stand up the chosen backend as a persistent, pinned service (approval
   needed for any new always-on process; GPU/VRAM is shared with serving —
   schedule accordingly, see GPU-MEMORY-PLAN.md).
3. In WebUI admin settings: enable Image Generation and Video Generation,
   add connections (ComfyUI URL/workflows or OpenAI-compatible endpoint),
   upload/verify workflows, set default models.
4. Enable the image/video feature for chat models (Default Features in model
   settings) and grant the video_generation permission.
5. Generated media then displays inline in chat natively.

Pros: fully maintained integration, native display, no custom code.
Cons: requires running an extra service and several admin setting changes.

### Option B — Repair oracle_models over HTTP

Keep tool-based specialists but make them container-safe:

- Rework `run_specialist` to call HTTP APIs (e.g. ComfyUI/sd-server for media)
  instead of host subprocesses, or expose a small pinned service the tool can
  reach over loopback.
- Correct the tool description (remove references to nonexistent tools).
- Ensure the tool is actually selectable/exposed in chats where needed.

Pros: keeps current architecture. Cons: custom code maintenance; adding media
services still requires approval; video via ComfyUI workflows is more setup.

### Option C — Do nothing yet

Record the diagnosis only; defer decisions.

## Guardrails observed during investigation

- No services were started/stopped permanently; a brief ComfyUI test instance
  was gracefully stopped to free GPU/VRAM for the serving path.
- No llama-swap/model configuration changes (absolutely forbidden without
  explicit owner approval).
- All database inspection was read-only.

## Sources

- WebUI backend source inside the deployed container (utils/tools.py gating,
  images/videos connections modules, middleware tool resolution).
- Official docs: Open WebUI "Images & Videos" / ComfyUI connection guides.
- Live DB/config inspection and real-browser conversation testing (evidence in
  benchmarks/2026-12-13-media-generation-diagnosis.json).
