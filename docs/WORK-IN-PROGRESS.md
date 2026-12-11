# Committed unfinished work

These files are preserved at the owner's request. Their presence in Git does
not mark the full installation complete. Do not run `install.sh all` to repair
a live workload.

- Qwen's active lock and registration scripts pin the owner-selected Tenet
  Qwen4 Abliterated Unslop v3 Q5_K_M checkpoint and its Q8 MTP/F16 projector.
  The active checkpoint remains unchanged. Separate filled 64K+512K occupancy
  and sustained concurrent throughput remain unproved.
- Artifact modules 90–92 downloaded and checksum-verified MiroThinker Heretic
  Q5_K_M, Hy-MT2 Heretic Q5_K_M and voidsip Gemma4 QAT Q4_0. They are staged
  outside runtime-watched folders; no specialist inference is certified.
- Module 36's additional Vulkan build, its SPIR-V dependency lock and the
  optional benchmark/drafter scripts remain unfinished or unvalidated. Neither
  primary GPU model was migrated to that runtime.
- `oracle/artifacts.py` adds separate specialist storage to avoid triggering live
  runtime watchers. The remaining broad brief is incomplete.

Local OpenCode setup and current operational limitations are in
[HANDOFF.md](HANDOFF.md). Preserve original Inkling v3.1 and Tenet Qwen.
