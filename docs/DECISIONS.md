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

- The owner approved the original ISTA Q8_0 n-gram table if BF16 cannot run
  with the replacement Private-AI-US ShortThink CodeAgent checkpoint. Both
  inspected Magnitude versions reject BF16; preserve the exact BF16 artifact
  for rollback and record Q8 explicitly rather than calling it BF16.
- The owner requested useful WebUI tools enabled by default, including existing
  chats. Set the supported owner Web Search preference to Always, enable native
  capabilities and keep search/fetch/time directly visible. Larger tools may use
  native discovery to reduce prompt overhead. Do not install unreviewed
  executable community functions merely to duplicate native WebUI capabilities.

- On 2026-12-10 the owner explicitly reverted Inkling to the original
  Inkling-2-Mini-Unbound v3.1 Q4_K_M on Magnitude 0.3.23 Vulkan, with its
  BF16 projector and DFlash2. After functional verification, leave this
  checkpoint, runtime and settings unchanged. Do not migrate it to llama.cpp,
  reintroduce ShortThink, or run optimization experiments without a new owner
  instruction. One shared-router restart was approved for this restoration;
  Qwen's checkpoint and settings must remain unchanged.


- Latest owner instruction: clear outstanding server requests and remove the
  retired inference component from services, model menus, installers and current
  documentation. Preserve Qwen ShortThink and original Inkling v3.1. Preserve
  private conversation histories and Git history.

- The owner authorized Magnitude 0.3.25 deployment with the existing inference
  launch-row patch preserved. This supersedes the earlier runtime version
  freeze only; retain Qwen ShortThink and original Inkling checkpoints and all
  unrelated model settings. After upgrading, set only Qwen `min_p=0.01` and
  `presence_penalty=1.5`; do not change its other sampling parameters.
