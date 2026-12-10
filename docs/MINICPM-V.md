# MiniCPM-V 4.6 CPU vision

The requested Abliterated AND Disinhibited Q8_0 language model and Q8_0 projector
are installed from `mradermacher/MiniCPM-V-4.6-Abliterated-AND-Disinhibited-GGUF`,
revision `9f0cf4b47cf9d36d5f80a621b8b30b0b78fdf67d`. The lock records both file
sizes and SHA-256 hashes. The upstream model card identifies the treadon source
and Apache-2.0 license. No remote model code is executed.

The existing pinned llama.cpp v1.1.1 CPU-only build loads both requested files,
with GPU layers zero and projector offload disabled. It allocates a 262,144-token
slot with Q8 K/V, mmap weights and persistent slot storage. A fully filled 256K
prompt has not been benchmarked.

Chat, automatic/forced function calling as tested, strict JSON schema, streaming
and red-image recognition passed. See the [functional report](../benchmarks/2026-12-10-minicpmv-functional.json).
Its sampled GPU counter is system-wide and includes another model's concurrent
GPU inference; this backend uses the CPU-only binary. The maintained router
subsequently returned a correct completion through public alias `minicpm-v`.
The deployed default disables thinking to preserve a fast ordinary chat path;
clients can explicitly override that supported parameter.

Install `minicpmv-artifacts` then `minicpmv-register`, after `llama-cpu` and the
core router. The registration module rechecks artifact hashes, starts a temporary
loopback backend, performs real inference/vision tests, releases that process
and registers the on-demand router entry. Its admission cost is 7GiB; startup
also checks actual available RAM while preserving 20GB headroom.

The alias is available through the model API and native OpenCode provider
configuration. WebUI reads the router's model list; its authenticated menu check
is recorded separately. It loads on demand under the existing boot-enabled
router rather than requiring every context/model to stay resident.

Rollback: preserve the artifacts and contexts, back up then remove only
`.oracle/registry/minicpmv-runtime.json`, regenerate the router configuration and
remove its optional client model entry. Do not remove WebUI histories.
