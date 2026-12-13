# Accepted decisions after the initial brief

Read this alongside [REQUIREMENTS.md](REQUIREMENTS.md). The full initial brief
remains the scope; these record explicit subsequent owner instructions.



- At the pre-reboot checkpoint the owner confirmed no physical BIOS access and
  questioned the 512MiB proposal. The initial candidate was revised to 4GiB UMA
  plus 96GiB GTT, pending physical recovery access and actual validation. No boot
  memory changes were staged. A restart alone cannot reclaim the fixed 64GiB.

- The owner subsequently selected shutdown rather than reboot to reconnect
  peripherals, tentatively accepted 4GiB UMA, then raised GPU performance
  concerns. No boot changes have been applied. The current recommendation is
  to retain the measured 64GiB profile until a controlled Magnitude/GTT
  comparison with physical recovery access. `safe-poweroff.sh` defaults to
  unchanged memory; staging the experimental 4GiB/96GiB profile requires an
  explicit flag and a settled owner decision.



- The owner interrupted the attempted shutdown because the memory plan was
  unresolved. All power actions and boot-memory changes are now on hold until
  the plan is settled and power action is explicitly approved. The latest
  discussion requests GPU-first memory tiering; native estimates and caveats
  are recorded in GPU-MEMORY-PLAN.md. These estimates are not allocation tests.

- The owner reduced both primary GPU deep-context targets from 1M to 512K
  (524,288 tokens) on 2026-12-10. Preserve the independent 64K conversation
  requirement. This supersedes earlier 1M planning figures in this history.

- The owner requested useful WebUI tools enabled by default, including existing
  chats. Set the supported owner Web Search preference to Always, enable native
  capabilities and keep search/fetch/time directly visible. Larger tools may use
  native discovery to reduce prompt overhead. Do not install unreviewed
  executable community functions merely to duplicate native WebUI capabilities.

- On 2026-12-10 the owner explicitly reverted Inkling to the original
  Inkling-2-Mini-Unbound v3.1 Q4_K_M on Magnitude 0.3.23 Vulkan, with its
  BF16 projector and DFlash2. After functional verification, leave this
  checkpoint, runtime and settings unchanged. Do not migrate it to llama.cpp,
  reintroduce abandoned variants, or run optimization experiments without a new owner
  instruction. One shared-router restart was approved for this restoration;
  Qwen's checkpoint and settings must remain unchanged.


- Latest owner instruction: clear outstanding server requests and remove the
  retired inference component from services, model menus, installers and current
  documentation. Preserve the currently pinned Tenet Qwen and original Inkling v3.1. Preserve
  private conversation histories and Git history.

- The owner authorized Magnitude 0.3.25 deployment with the existing inference
  launch-row patch preserved. This supersedes the earlier runtime version
  freeze only; retain the currently pinned Tenet Qwen and original Inkling checkpoints and all
  unrelated model settings. After upgrading, set only Qwen `min_p=0.01` and
  `presence_penalty=1.5`; do not change its other sampling parameters.

- On 2026-12-11 the owner rejected both earlier Qwen alternatives and selected
  the already-downloaded Tenet Qwen4 Abliterated Unslop v3 Q5_K_M. The exact
  source is pinned in `config/qwen4.lock.json`. All older Qwen checkpoint
  selections in earlier conversation history are superseded. Never restore an
  older model from a backup, source pin or benchmark. The retired alternate
  Qwen/Inkling weight directories and active registrations must be removed.
  Keep menu labels in configuration; model weight files must remain byte-identical
  to their pinned upstream checksums.

- On 2026-12-13 the owner approved Option 1 (native ComfyUI integration) for
  WebUI media generation and directed autonomous completion of both tracks:
  media generation AND image display from links. ComfyUI 0.48.0 is deployed as
  the persistent loopback service `oracle-comfyui.service` with FLUX-3 image
  and Wan2.2 video workflows validated end-to-end through WebUI's native
  connections (see docs/MEDIA-GENERATION.md). For URL/image display, the
  owner approved all three enhancement paths: model guidance via memories,
  user documentation, and tooling — delivered as an enhanced `fetch_url` tool
  with image extraction plus updated product-guidance memory (see
  docs/URL-IMAGE-DISPLAY.md).

- Owner directive on 2026-12-13: once an approach is approved, proceed without
  per-step permission checks until the task is finished; only re-confirm steps
  touching the model serving stack, llama-swap configuration, reboots or the
  agent's own session. This autonomy policy is recorded in AGENTS.md.

- Owner directive on 2026-12-13 (task-completion policy): when working on
  deep-research/batch tasks, always pick up new tasks and continue
  until the entire job is fully done.
  Never stop after a partial portion — no pausing after a batch, round or
  sub-goal. Proceed through all remaining work unless truly blocked or owner
  approval is mandatory. Recorded in AGENTS.md (Deep research guidance).
