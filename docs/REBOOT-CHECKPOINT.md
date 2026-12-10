# Oracle checkpoint — 2026-12-10

Read `AGENTS.md`, `docs/REQUIREMENTS.md`, `docs/DECISIONS.md` and this file before
resuming. The full turnkey installation remains unfinished. The owner asked to
commit or ignore every change, save state and shut down to reconnect peripherals.
**Shutdown replaces the earlier reboot request. No git reset is authorized.**

## Power actions on hold

The owner interrupted the shutdown attempt and explicitly stated that the
memory plan had not been agreed. Do not reboot, shut down or stage memory
changes without a newly settled plan and explicit power-action approval. See
`docs/GPU-MEMORY-PLAN.md` for the latest read-only estimates and tier-policy
discussion.

## Highest priority on resume

The owner explicitly elevated **Inkling and Qwen4, each with a 64K normal
conversation and 1M deep-context profile**, above CPU/NPU work and the rest of
the installation. Both GPU models should remain resident at standard startup
with their requested contexts if validated feasible. The current single-GPU
runtime configuration does not achieve that. Investigate actual Magnitude
multi-model/context residency and measure full memory use and inference before
claiming support. CPU/NPU models are a bonus and must yield memory/scheduling
priority; do not delete their weights based on an untested capacity estimate.
Complete this GPU work before resuming the multimedia/learning backlog.

## Memory decision and shutdown

No BIOS, TTM or initramfs memory change has been applied. The system still has
64GiB fixed GPU VRAM, about 61.44GiB visible Linux RAM and 30.72GiB GTT.
The original 512MiB proposal was too aggressive to present as guaranteed.
The owner tentatively accepted 4GiB, then questioned Qwen4 performance. The
current recommendation is to keep the tested 64GiB profile until a controlled
comparison is possible. Magnitude performance at 4GiB UMA has not been tested.

`scripts/safe-poweroff.sh` saves consistent SQLite/configuration backups, checks
for active package/download processes and a clean Git tree, flushes data and
requests shutdown. Its default **does not change memory configuration**.
Administrator authentication is required on this host; this tool session's
`sudo -n` was rejected and logind reports authentication is required.

Only after an explicit decision to test the alternative profile, the optional
`--stage-4g-profile` mode stages 96GiB TTM for a planned 4GiB BIOS reservation.
It preserves `/boot/initrd.img-<current-kernel>.oracle-before-memory` before
regenerating only the current kernel's initramfs. The stage/apply path is still
untested and is not executed by default. A mapping ceiling is not a reservation
or a guarantee of application compatibility or 100GiB contiguous allocation.

Reported EVO-X2 BIOS path: tap **Esc** at power-on, then **Advanced → GFX
Configuration → iGPU Configuration → UMA_SPECIFIED → UMA Frame Buffer Size**.
Select **4G** only if proceeding with that experimental profile, then Save & Exit.
This path is from an EVO-X2 walkthrough, not direct inspection of BIOS 1.13:
https://minipcmin.com/2026/06/18/gmktec-evo-x2-bios%E3%81%AE%E7%A2%BA%E8%AA%8D%E6%96%B9%E6%B3%95%E3%83%BB%E8%A8%AD%E5%AE%9A%E5%A4%89%E6%9B%B4%E6%89%8B%E9%A0%86%EF%BD%9Cvram%E5%89%B2%E3%82%8A%E5%BD%93%E3%81%A6%E3%81%A8%E3%82%A2/

## Preserved state

All credentials, weights, caches and private histories remain ignored under
`.oracle/`. `scripts/save-restart-checkpoint.sh` created verified, consistent
SQLite backups of WebUI/Chroma, OpenCode, Hermes and router state, plus private
secrets, registry, contexts and configuration copies. The latest backup path is
in `.oracle/backups/PRE-REBOOT-LATEST`; its manifest records file hashes.
Weights are preserved in place rather than copied into Git or duplicated.

The pre-shutdown audit found no active apt/dpkg/uv/curl transaction. All these
units were enabled and active: oracle-gateway, oracle-hermes, oracle-opencode,
oracle-webui, oracle-private-network, oracle-search and Docker. Existing SSH,
router configuration and tailnet credentials are unchanged.

Private access after startup:
- Web chat: https://oracle-prague.tail07fa76.ts.net/
- Model API: https://oracle-prague.tail07fa76.ts.net:8444/v1
- Local client: `opencode auth login https://oracle-prague.tail07fa76.ts.net`
  once, then plain `opencode` in the local repository. See `docs/ACCESS.md`.
- Optional remote OpenCode workspace: private HTTPS port 8443; it is separate
  from the local-client workflow.

The current router permits only one GPU runtime. Simultaneous Inkling and Qwen4
residency with two 64K contexts is not validated; neither are two resident 1M
contexts. Do not equate the 64GiB reservation with a proven concurrency limit.

## Exact stopping point

Committed, actual checks passed for:
- Flash Next's exact SC117 IQ3_S target/projector with compatible shared Q8 MTP;
  chat/tools/JSON/SSE/vision and authenticated WebUI menu discovery. Cold load
  took about six minutes; full context/offload performance remains pending.
- Five Codex histories through maintained session-migrate and native OpenCode
  import/export, with no missing visible messages and synthetic continuation.
- Hermes 1.0.0: local Inkling inference, native file/SearXNG search tools,
  authenticated native API, real filesystem MCP discovery/execution and an
  actual inference response after its enabled boot unit was installed.
- Maintained filesystem MCP 2.4.2 with locked dependencies, isolated Node
  24.24.0, real file reading and denial outside its allowed root.
- Exact MiniCPM-V Abliterated AND Disinhibited Q8 + Q8 projector on CPU;
  256K slot, chat/tools/JSON/SSE/vision and production router inference.
- Exact Nanbeige Heretic Q6_K on CPU; 256K slot, chat, automatic tool/result
  round-trip and SSE. Strict JSON/forced-function grammar and zero reasoning
  budget fail in the pinned generic-template parser and are documented.
- Isolated AMD PyTorch 2.12.0+ROCm7.14.0/gfx1151: actual float32/float16/BF16
  GPU matrix operations. It still reports the current fixed 64GiB GPU pool.

Work in progress saved without claiming complete functionality:
- Official stable-diffusion.cpp Vulkan binary installed; CLI works. Actual
  rendering and GPU placement have not been tested.
- FLUX 3 Klein Q8, abliterated Q6_K encoder and VAE are fully downloaded and
  checksum-verified; no generated image yet.
- ComfyUI 0.48.0 source is downloaded/checksum-pinned. Dependency resolution
  failed because AMD's index returned HTTP 403 for an absent frontend package.
  Resolve the public-index fallback while retaining the tested Torch pins.
  No ComfyUI environment or service has been installed.

## Resume order

1. Verify boot ID, service enablement/readiness, private HTTPS, model API and
   histories. A physical cold power-cycle has not yet been validated. Avoid
   rerunning the whole installer just to check startup.
2. If BIOS changed, first record actual MemTotal/VRAM/GTT/TTM values. Repeat
   HIP/Vulkan allocations and real Magnitude/Qwen4/llama.cpp/FLM inference,
   then compare throughput and RAM reclamation before increasing budgets.
   The current service RAM slice/router budgets were sized for the old split.
   Keep 20GB actual RAM headroom and 20% SSD free space.
3. Resolve the highest-priority GPU model/context residency requirement above.
   Treat 1M context allocation/inference and measured performance as acceptance
   criteria, not merely a client label. Then finish ComfyUI dependency isolation and actual FLUX renders through Vulkan
   and ROCm as appropriate, with centralized GPU scheduling.
4. Test Hermes's configured four-family MoA council, debate/escalation and
   private WebUI agent integration. A listed preset is not a tested council.
5. Finish requested 1M Qwen4/Inkling profiles, all full-context benchmarks,
   measured SSD expert/ngram placement, speculative acceptance and performance
   tuning. Current Qwen4 normal profile is 64K; no selectable validated 1M yet.
6. Complete remaining specialists: MiroThinker, Hy-MT2, Gemma4, Ling+adapter,
   PaddleOCR-VL, Molmo3 spatial functions, Unlimited-SVG and TRELLIS.2.
7. Complete LTX-2.5/encoder, Hummingbird-XT, Alpha Gen, OmniVoice and YuE
   isolated pipelines and actual generated outputs. Preserve exact checkpoints.
8. Finish browser/CAD/media MCP integrations and the complete maintained
   model-management acquisition/approval/load/infer/unload/reclamation workflow.
9. Finish Crawl4AI/Qdrant/reranking/incremental local RAG/citations and actual
   WebUI search-tool execution. WebUI currently uses Chroma plus BGE-M3.
10. Finish Songe/Unsloth/Letta, learning/distillation safeguards, recovery/WOL/
    watchdog/Tapo P110, API conformance, OpenCode IDE/ACP and startup tests.
    Tapo LAN address/access remain unavailable. Tailscale hosted coordination
    remains the accepted exception to fully self-hosted WireGuard/per-peer PSKs.

Use `config/components.json` and the original requirements to track all remaining
work. No Halogen, replacement gateway, credentials or model weights in Git.
