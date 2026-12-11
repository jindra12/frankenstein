# Nanbeige 4.1 3B Heretic

The exact Q6_K checkpoint is installed from
`mradermacher/Nanbeige4.1-3B-heretic-GGUF` revision
`84bc9bf1c3115c601be9ad722b09dc0caf8b91cc`. The model card identifies the
heretic-org source and Apache-2.0 license. File size and SHA-256 are pinned in
`config/nanbeige.lock.json`.

The pinned llama.cpp v1.1.1 CPU-only runtime loads mmap weights, Q8 K/V and one
262,144-token slot. Actual arithmetic, automatic tool selection, a full tool
result round-trip and streaming passed. The measured chat decode rate was
35.7 tokens/second; the short native test suite took 28.6 seconds. A full 256K
prompt has not been benchmarked.

The pinned runtime's generic template grammar fails to initialize for forced
function calls and strict JSON output. Zero reasoning budget triggers the same
failure. These modes remain unsupported; automatic tool calls work with enough
output tokens for the model's native reasoning. This is recorded explicitly in
the runtime registry and model metadata, not hidden by replacing weights or
editing the model's template.

Install `nanbeige-artifacts` then `nanbeige-register`, after the CPU runtime and
core router. The registration module checks artifact hashes, runs native tests,
releases its temporary backend and registers the `nanbeige` alias on demand.
Its capacity cost is 16GiB and startup checks actual RAM availability. It shares the
existing boot-enabled router; no standalone model must remain resident.

See the dated benchmark for exact results and limitations. Rollback by backing
up/removing only `.oracle/registry/nanbeige-runtime.json` and regenerating the
router configuration. Preserve models, slot data and chat histories.
