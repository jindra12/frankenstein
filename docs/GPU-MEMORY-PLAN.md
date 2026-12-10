# GPU memory planning — estimates, not deployment approval

No BIOS, TTM, service-limit or model-context setting was changed for this
investigation. No shutdown/reboot is authorized while the owner is discussing
this plan. Priority remains Inkling and Qwen4, each with a 64K conversation and
1M deep context; CPU/NPU work is secondary.

Read-only Magnitude 0.3.23 `models show --json` and `models context --json`
provided the current native assessments. The exact-checkpoint historical
Inkling assessment supplies a full-resident 1M figure; the current restricted
planner streams Inkling and rejects 1M at its minimum estimated footprint.
Raw results remain private under `.oracle/*-memory-{show,context}.json`.
The extracted numbers and assumptions are in
`benchmarks/2026-12-10-gpu-memory-estimates.json`.

| Configuration | Estimated live memory |
|---|---:|
| Inkling, 64K | 22.4GiB |
| Qwen4, 64K | 21.6GiB |
| Inkling + Qwen4, 64K each | 44.0GiB |
| Inkling, 1M plus an additional 64K, shared weights | about 58.8GiB |
| Qwen4, 1M plus an additional 64K, shared weights | about 38.4GiB |
| Both, each with 1M + 64K, shared weights | about 97.2GiB; plan roughly 97–100GiB |
| Flash Next, 256K, streamed experts/ngram | 39.0GiB |
| Inkling 1M + 64K, plus Flash Next 256K | about 97.8GiB under those streaming assumptions |

These are planner estimates, not simultaneous allocations or measured throughput.
They include the corresponding planner's draft/auxiliary/runtime budget. Adding
an independent 64K context here adds its context bytes only; that assumes the
runtime shares model/drafter weights between sessions. Separate processes that
duplicate GPU weights require more memory and can make the full combination
unviable with the required headroom. Multiple live contexts and shared weights
must be verified in the actual runtime.

Qwen's approximately 19.9GiB n-gram lookup table is on SSD in these estimates.
Flash Next's plan puts approximately 25.4GiB of expert data plus 26.6GiB of
lookup data on SSD. Moving those files fully into RAM increases the footprint.
A full 1M prompt also needs prefill peak measurement and long-context quality
and speed tests; an empty configured context does not establish those results.
Requested Q8 KV precision must be checked against actual runtime allocation.

The current `oracle-ai.slice` hard memory limit is 41,963,515,904 bytes
(39.08GiB). Magnitude's current planner reflects that limit: Inkling's minimum
1M plan is 43,993,650,718 bytes, giving a matching 2,030,134,814-byte shortfall.
This configured limit is not the machine's complete 128GiB physical capacity.
Deleting CPU/NPU weights would not change the service limit or the router's
single GPU slot. Rework GPU versus host accounting with actual measurements;
do not simply remove the host safety boundary.

A candidate to investigate before changing BIOS is retaining 64GiB fixed VRAM
and testing a larger, host-safe GTT ceiling. Current visible Linux memory minus
20GB operational headroom and 4GB OS/interfaces gives about 39.08GiB. A 39GiB
GTT ceiling would describe separate pools totaling roughly 103GiB. It neither
reserves that memory nor proves that Magnitude can allocate across both pools.
Do not apply it without checking runtime allocation support, live host overhead,
reclamation and full-context throughput. The alternative 4GiB/96GiB profile is
also still experimental and unapplied.

## Proposed tier policy and its limits

The owner proposed GPU memory, then ordinary RAM, then dedicated swap, then
remaining SSD; CPU models would omit the GPU tier. This is a useful priority
policy but cannot be promised as a transparent chain for every allocation:

- GPU models get the first RAM budget and GPU-accessible allocation paths.
  CPU/NPU jobs are admitted only from spare capacity and yield when necessary.
- Host/GTT fallback needs native runtime support. GPU and CPU pools on this APU
  use the same physical DRAM and must not be double-counted.
- The 64GiB emergency swap can back eligible pageable host allocations. It is
  not a guaranteed rescue for device or pinned allocations; a model can still
  fail allocation while swap and disk space remain free.
- Remaining SSD capacity must be used through explicit expert/ngram streaming,
  file-backed weight mappings, or saved/suspended contexts supported by the
  runtime. It is not automatically a fourth memory pool. Swap and these files
  also use the same NVMe device, so they compete for bandwidth.
- Clean file-backed weights can be reclaimed and reread from their original
  files; forcing their access through swap first adds unnecessary copying.
  Native SSD streaming can therefore be preferable before swap for such data.
- Preserve 20GB real operational headroom and 20% SSD free space. Do not promise
  RAM-speed full-context decoding once working data must be fetched from SSD.

Sources for allocation distinctions:
https://rocm.docs.amd.com/projects/HIP/en/latest/how-to/hip_runtime_api/memory_management.html
https://rocm.docs.amd.com/projects/HIP/en/latest/how-to/hip_runtime_api/memory_management/host_memory.html

Next: verify actual multi-model/multi-context support, shared weight residency,
KV precision and prefill peaks; then benchmark the GPU-first profiles before
choosing any BIOS/TTM change. No automatic filesystem-wide swap expansion is
configured or authorized by this planning document.
