# Accepted decisions after the initial brief

Read this alongside [REQUIREMENTS.md](REQUIREMENTS.md). The full initial brief
remains the scope; these record explicit subsequent owner instructions.

- Use maintained applications and native integration tools. Do not write custom
  gateways or replacement applications. The custom Python gateway was removed;
  official llama-swap supplies routing and capacity management. Bash installation,
  configuration and verification helpers remain part of the requested repository.
- MiniCPM5 is rejected by Magnitude 0.3.23 (`minicpm5_moe`). The owner approved
  a compatible CPU runtime with memory-mapped/offloaded weights where possible.
  The exact checkpoint runs through llama.cpp CPU mmap with DSpark and Q8 KV.
- The owner approved root-LV expansion after verifying the LVM layout and supplied
  repository-only Git identity `jindra12 <jindra12.underdark@gmail.com>`.
- Do not reboot without approval. Target a small BIOS UMA reservation and up to
  100GiB dynamic GPU mappings while retaining 20GB actual RAM headroom. The TTM
  script is prepared; BIOS changes and post-boot validation are still required.
- Startup must work without physical login: interfaces, services, configurations,
  histories and caches persist. Models load on demand; not every model/context
  should remain resident. A cold power-cycle test remains pending.
- With no inbound endpoint and no router changes, the owner approved Tailscale
  with Google SSO and private HTTPS. The owner later explicitly selected tailnet
  device/SSO access without a second model-API password. This does not constitute
  completion of fully self-hosted WireGuard with independent per-peer PSKs.
- OpenCode runs on the computer where the owner launches it; its tools operate
  on that computer's repository. Oracle supplies inference only. Use native
  OpenCode provider discovery/login and ordinary package-manager installations,
  not downloaded setup scripts, hand-edited password variables or SSH tunnels.
  The optional server-side OpenCode service is a separate remote workspace.
- Codex migration uses maintained session-migrate plus official OpenCode native
  import/export. Original histories and private snapshots must be preserved.
  This is snapshot migration, not unimplemented live synchronization.
- Do not create model entries such as the unwanted Prague Weather model.
  That entry was removed and assistant model/tool authoring disabled by default
  in WebUI; owner Workspace administration remains available.
- Qwen4 currently serves 64K. The requested 1M deep session must be configured
  and validated in the runtime before exposing a separate selectable profile.
  A client-side context label is not validation.
- The owner asked to repair GPT-OSS conversation quality rather than leave
  repetitive output. The requested checkpoint remains intact; a conservative
  sampling profile passed eight synthetic conversation cases through deployed
  defaults. Continue broader verification rather than treating that as a general
  language-quality guarantee.
- The latest instruction is to continue the entire installation, including
  Hermes, remaining models, specialist capabilities, multimedia, RAG, MCP,
  recovery and learning. Do not stop at an access fix or produce a handoff
  instead of completing authorized work.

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

- Latest priority: Inkling and Qwen4 each need 64K conversation and 1M deep
  profiles with validated residency/performance. The owner wants both GPU models
  resident at ordinary startup. CPU/NPU models are explicitly secondary and
  must yield resources; do not delete weights merely from untested estimates.
  The existing one-GPU-runtime configuration and unvalidated 1M profiles do not
  yet satisfy this requirement. Resume this work before multimedia/learning.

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
