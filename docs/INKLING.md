# Active Inkling — restored original checkpoint

The owner restored Inkling-2-Mini-Unbound v3.1 Prime Q4_K_M on 2026-12-10.
Magnitude 0.3.23 Vulkan remains the runtime, with the original BF16 vision
projector and Magnitude DFlash2 BF16 draft. ShortThink V2.1 is retired and its
files remain private on disk; no weights were deleted. No llama.cpp migration
was deployed.

Exact revisions, sizes and checksums are pinned in
[inkling.lock.json](../config/inkling.lock.json). All three existing files were
verified against those checksums before registration. Modules 40, 42 and 50
remain executable and available through the main installer as
`inkling-artifacts`, `inkling-register` and `inkling-validate`.

The native model ID is
`local:inkling-2-mini-unbound-v3.1-q4_k_m:f35bad78852c`.
WebUI and OpenCode keep their existing `inkling` / `inkling-deep` selections.
The configured capacity remains 512K; the independent 64K conversation target,
KV configuration, operational headroom and GPU protection groups are unchanged.
Filled simultaneous 64K+512K context retention is still unproved.

Both direct Magnitude validation and the deployed shared API passed chat,
automatic tool selection, tool-result handling, explicit JSON, streaming and
BF16-projector vision. DFlash2 accepted draft tokens. See the
[restoration evidence](../benchmarks/2026-12-10-inkling-v31-restored.json).
The first routed request includes startup/loading overhead; warmed timings are
recorded separately for every check. These small functional checks do not prove
long-context throughput.

The owner approved one shared-router restart to publish the restored native ID;
Qwen's checkpoint and configuration were unchanged. Boot preload now uses the
original Inkling ID. Private previous registry/config snapshots remain under
`.oracle/backups/inkling-switch/` and `.oracle/backups/router/`.

**Owner instruction: leave this working checkpoint, runtime and configuration
unchanged.** Do not switch it to ShortThink or llama.cpp, change speculative
settings, or run tuning experiments without a new explicit owner instruction.
Do not apply historical rollback snapshots without separately reviewing Qwen
and the rest of the live configuration.
