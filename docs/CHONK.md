# Nemo Chonk deployment

Owner decisions, 2026-12-17: Chonk is the primary chat model, runs on the Radeon
8060S through a separate llama.cpp Vulkan server, and never belongs to Magnitude.
Qwen remains available exclusively through Magnitude and is not preloaded.
ComfyUI is a manual user service: installed, disabled at boot, currently stopped.
There is no fixed RAM reservation. The owner explicitly removed the earlier RAM
headroom policy; the Chonk launcher does not enforce a fixed memory reserve.
The original brief in REQUIREMENTS.md is historical where newer decisions differ.
Session identity correction (2026-12-17): this assistant is Nemo Chonk
(`oracle/chonk-256k`), not Qwen.

## Exact checkpoint and runtime

- AtomicChat/NemoChonk-Nano-95B-A7B-Preview-Uncensored-GGUF, revision
  `ee4c954a11a52edd92e3ed1a407eb3802f6a0e72`, Q4_K_M, 59,052,890,656 bytes in two shards.
- Both shards verified against Hugging Face LFS SHA-256 values in
  `config/chonk.lock.json`. The differently sized files under
  `~/downloads/chonk-build` are not served.
- llama.cpp upstream NemoChonk branch commit
  `6bfdc865a5054133300298863aaf048164f9cfd4`, Vulkan enabled, native x86 CPU fallback
  kernels compiled. No model file, header or tokenizer metadata was modified.
- GPU device: Vulkan0, AMD Radeon 8060S (RADV STRIX_HALO). All layers requested on GPU.
- Loopback `127.0.0.1:10132`; router model ID `chonk`; public API remains private tailnet.
- Three slots, each 524,288 tokens: `-c 1572864 -np 3`, Q8_0 K/V, flash attention.
- Tool-aware external Jinja template derived from upstream Ministral-3 reasoning
  template at the same revision. The original source SHA and local SHA are pinned
  separately. Copilot sends consecutive user/context messages: the external
  template's alternation assertion is removed; Mistral tool delimiters are retained. The
  overly verbose upstream fallback system instruction is replaced with a concise
  default, and AtomicChat MODEL_SETTINGS preserve selectable low/high/max effort.
  The AtomicChat embedded template ignores tools and must not be used for agents.

The publisher documents its earlier build as text-only/2K. The newer upstream
revision adds sparse attention and MTP support. This deployment validates allocation
of three 512K slots, not three simultaneously filled 512K conversations. Vision and
speculative decoding are not enabled or claimed for this Chonk deployment.

## Frontends and startup

Copilot defaults to `oracle/chonk` for new sessions. Its model menu contains
Nemo Chonk 64K, Nemo Chonk 256K and Nemo Chonk 512K. All three profiles use the
same backend `chonk`; their prompt/output budgets differ. Restart Copilot to read
an updated provider menu. Existing sessions may retain their prior model selection.
WebUI has the same three native workspace profiles and defaults new chats to Chonk.
The server has three 512K slots; frontend profiles are not separate model copies.

The enabled `oracle-gateway.service` owns the native Chonk child process and uses
`hooks.on_startup.preload = ["chonk"]`. Qwen is not in the boot preload. The old
Gufo launcher deliberately exits and its installation module skips Gufo while
Qwen's runtime target is Magnitude. Physical cold boot has not been tested here.

## Reproduction and verification

Run the registered installer components in order:

```bash
./install.sh chonk-runtime
./install.sh chonk-artifacts
./install.sh chonk-validate
./install.sh chonk-clients
```

The runtime module refuses modified or differently pinned source checkouts.
The artifact module verifies exact checksums and preserves the disk-space policy.
Client promotion requires a passing `benchmarks/chonk-functional.json`.
The service remains controlled by the maintained router; no custom inference gateway.

Measured GPU short generations: 35.17, 43.67 and 43.99 tokens/sec; a routed greeting
measured 38.18 tokens/sec. These include reasoning tokens, not only visible answer
text. CPU-only reference was 20.5 tokens/sec and is not the deployed launcher.
Prompt processing, long context and concurrent generations have different speeds.
The functional report records real chat, tool calls, tool-result use, slot allocation
and observed available memory. No fully occupied long-context throughput claim.

## Recovery / rollback

Owner-authorized deployment backups are under `.oracle/backups/chonk/` and contain
private local configuration; never commit them. To revert a frontend default, use
Copilot's `copilot config model <provider/model>` and WebUI's native model settings.
The Gufo path remains disabled: do not restore an old router backup wholesale.
Use `scripts/model-status.py` to inspect state and the existing queue/reset scripts
for owner-requested runtime shutdown. Never start a stopped service without approval.

## Reasoning controls

Chonk supports low, high and max reasoning. Copilot advertises these exact levels
through `capabilities.supports.reasoning_effort`. Use `/model`, highlight Chonk,
and use left/right to pick a level, or run `copilot --reasoning-effort high`.
The persistent default is `copilot config effortLevel low` (or high/max).
WebUI exposes a native **Reasoning** model control on each of the three Chonk
profiles, with Low, High and Max options. Refresh the browser to reload metadata.
The selection sends the top-level `reasoning_effort` parameter to llama.cpp;
the external Jinja template writes that value into Mistral MODEL_SETTINGS.

Sources: [Copilot provider capabilities](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-config-dir-reference#supported-model-features),
[Mistral original checkpoint](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview),
[AtomicChat checkpoint](https://huggingface.co/AtomicChat/NemoChonk-Nano-95B-A7B-Preview-Uncensored-GGUF).

## Serial Magnitude check

Both Magnitude profiles were configured for 512K (524,288 tokens); only tiny
prompts were tested, not fully occupied contexts. After finishing Chonk, it was
unloaded; Qwen returned “Qwen ready” in 183 seconds
including its first Magnitude load, then was unloaded. Inkling returned “Inkling
ready” in 32 seconds including load, then was unloaded. Chonk was restored.
Evidence: `benchmarks/magnitude-serial-smoke-2026-12-17.json`.

Deep research uses `scripts/run-deep-research.sh`: max reasoning for the
coordinator and Copilot workers in a separate native settings profile; ordinary
chat defaults remain low. WebUI's running control bridge invokes this same
launcher. Native configuration readback and dispatch were checked without
launching a research task. CPU specialists are not advertised as having an
effort selector when their underlying model lacks one.

The documentation RAG refresh was attempted after the edits but its embedding
endpoint was unavailable. The authoritative document is on disk; semantic-index
refresh remains pending rather than silently starting another model.
