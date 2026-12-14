# 2026-12-14 video generation e2e + alpha transparency

- results-video-generation.json: chat-level Playwright e2e on qwen4 — PASS after
  the wan-a14b-distill dual-sampler latent-chaining fix (flat-blob root cause).
  video.mp4 = production clip; frame-{start,mid,end}.png = evidence frames.
- results-alpha.json: wan-a14b-alpha (BiRefNet matte -> vp9 webm) verified via
  direct ComfyUI and the WebUI generations API; served file keeps real alpha.
- video-alpha-webui-served.webm / video-alpha.webm: transparent clips.
