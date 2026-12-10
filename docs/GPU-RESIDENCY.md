# GPU residency and revised deep contexts

The current target is Inkling and Qwen4, each with a 512K deep session and an
independent 64K conversation. The owner reduced both former 1M targets on
2026-12-10. Original requirements and older benchmark files retain their
historical figures; this decision supersedes those targets.

## Applied runtime correction

One Magnitude 0.3.23 service has a singleton model-residency actor. Loading
Qwen replaced Inkling even when bypassing llama-swap. It was not evidence that
the physical memory could not hold both models.

The installation now uses two official Magnitude profiles:

- Inkling: isolated data/settings/state under
  `.oracle/magnitude-isolation/inkling`, loopback port 10106.
- Qwen4: original owner profile, loopback port 10100. Flash Next shares this
  primary runtime and therefore replaces Qwen when selected.

The upstream `MAGNITUDE_DEV_DATA_DIR` and `MAGNITUDE_DEV_PORT` profile controls
are implemented and covered by upstream installed-application acceptance tests.
They are internal profile controls, so upgrades require revalidation. No fork
or custom inference service is involved. Both profiles reference the existing
weights and share upstream checksum-validated runtime downloads; ownership,
model contexts and tuning caches are separate.

Source:
https://github.com/magnitudedev/magnitude/blob/3fbd80ca2c78e5061b095a500c72466398243fed/packages/daemon-management/src/desktop-native/application-bootstrap.ts

`modules/33-magnitude-profiles.sh` prepares the profile. The maintained
llama-swap configuration assigns separate GPU slots to Inkling and the primary
runtime. A third capacity key prevents Qwen and Flash Next from starting
competing owners on port 10100. Both processes inherit the systemd owner's
render/video groups and unlimited memlock. The Inkling launcher refuses to run
without usable render-device access.

## Measurement

Direct native requests and requests through the deployed normal API passed
short inference and concurrent requests with both models remaining Ready on
Vulkan. The routed test recorded 38,131,249,152 bytes peak VRAM use,
2,179,280,896 bytes peak GTT use, at least 52,408,741,888 bytes Linux
MemAvailable, and no swap growth. The configured limit was 64K per model;
these were short prompts, not filled 64K caches.

Evidence: [dual-model measurements](../benchmarks/2026-12-10-dual-gpu-residency.json).
The earlier isolated attempt lacked render-group membership and fell back to
CPU. It was rejected as a GPU benchmark. The harness now explicitly checks
Vulkan discovery and actual resident execution backend.

Both profiles also passed concurrent short inference with 512K capacity
configured. Peak VRAM was 39,854,649,344 bytes, peak GTT 4,938,010,624 bytes,
and minimum MemAvailable 38,952,067,072 bytes. Swap use decreased slightly.
See [512K capacity measurements](../benchmarks/2026-12-10-512k-dual-gpu.json).
Filled-context prefill/decode, additional independent 64K sessions, reclamation
and long-context quality remain unvalidated.
Speculative draft/acceptance counters exist for both models, but a controlled
enabled/disabled performance comparison remains pending.

## Startup and clients

llama-swap's official startup preload hook starts Inkling and Qwen4. The launch
scripts use the official CLI to select the configured context capacity and
request model loading once the native service is available. Startup success
still requires actual native Ready state and inference, not just HTTP health.
The router keeps these two processes beyond its ordinary idle TTL. Magnitude
itself can release a model after an hour idle or under memory pressure; this
native behavior has not been disabled. A physical cold-boot test remains pending.

The ordinary OpenCode choices `oracle/inkling` and `oracle/qwen4` retain 64K
client limits. Deep aliases `oracle/inkling-deep` and `oracle/qwen4-deep` use
512K client limits and share the same model processes and weights. Select a
deep model using OpenCode's `/model` menu in a separate session. The underlying
native capacity must be validated before treating the whole advertised window
as tested. Existing client configuration snapshots may need provider login
again to obtain updated discovery configuration.

Both GPU entries have higher eviction cost than bonus CPU/NPU entries. This
is a preference, not absolute protection from capacity-driven eviction. The
router's host-cost estimates are separate from physical VRAM and still need
full-context and bonus-workload measurement. The live 20GB RAM headroom and
20% SSD requirements remain; no BIOS/TTM change or power action was applied.

## Rollback

Restore the previous `configure-llama-swap.py` configuration (Inkling on the
original port, one GPU slot, no deep aliases or startup preload), regenerate
the router file, and restart `oracle-gateway.service` using owner controls.
This restores the known single-resident-model limitation. Preserve the private
profile directory, weights and histories for recovery. Do not restore the
erroneous aggregate RAM/swap cap as part of this rollback.

## Client reasoning controls and runtime regression

The former router injected `chat_template_kwargs.enable_thinking=false` into
GPU requests. OpenCode also supplied `reasoning_effort`, which Magnitude rejects
as conflicting. The GPU routes now preserve client reasoning controls without
injecting either form. An exact effort-only request changed from HTTP 400 to
200. Eight integration checks cover Qwen and the Inkling deep alias, including
valid effort-none/low, valid template-only control and deliberate invalid
mixed controls. See `benchmarks/2026-12-10-reasoning-controls.json`.

The reported `launch class requires 513 rows but the limit is 512` is a
separate native Qwen error, confirmed in live logs during an agent-driven
conversation migration. It is not the 512K context limit. Sequential and
concurrent synthetic tool-result continuations around 33K–43K prompt tokens
pass, so the exact failing request remains unresolved. The official 0.3.25
patch is being evaluated separately; it has not replaced the deployed runtime.
Do not mark this error resolved from the short capacity tests.

Display names are supplied through llama-swap's native `name` field and the
OpenCode provider model names: Inkling, Qwen4, Qwen Flash Next, MiniCPM5,
MiniCPM-V, Nanbeige and GPT-OSS. API identifiers remain unchanged.
