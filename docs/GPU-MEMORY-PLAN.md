# GPU memory planning — estimates, not deployment approval



## Historical 1M planning estimates (superseded target)

Read-only Magnitude 0.3.23 `models show --json` and `models context --json`
provided the current native assessments. The earlier restricted planner rejected Inkling 1M at its minimum estimated
footprint. The exact-checkpoint historical assessment supplies the full-resident
1M figure below; the erroneous service cap has since been removed.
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

## Applied correction and measured result

The former `oracle-ai.slice` limit of 41,963,515,904 bytes (39.08GiB)
incorrectly capped every inference allocation and disabled swap. Magnitude
used it as the capacity of its entire unified-memory domain. This was an
installation error, not a physical hardware limit.

The owner applied `sudo ./scripts/memory-accounting-setup.sh`. The previous
slice was backed up under `/var/lib/oracle/backups/memory-accounting/`.
`memory.high`, `memory.max` and `memory.swap.max` now all read `max`.
The reusable service installer uses the same accounting-only slice. Actual
20GB RAM admission and 20% SSD checks remain; accounting does not impose a
second artificial limit on device memory. Eligible host pages may now swap.
Rollback: restore the backed-up slice, daemon-reload, restore its runtime
properties and restart the inference parent; this would reinstate the known
restriction and is not recommended as a normal configuration.

Magnitude 0.3.23 now detects 65,963,515,904 bytes (61.44GiB), matching
Linux-visible RAM. It still does not report the separate 64GiB firmware GPU
reservation as additional unified-memory capacity. No false hardware-capacity
override was applied.

A short real 64K-configured inference trial recorded:

| Observation | Result |
|---|---:|
| Minimum Linux MemAvailable | 55,099,043,840 bytes (51.31GiB) |
| Peak measured VRAM use | 20,225,597,440 bytes (18.84GiB) |
| Peak measured GTT use | 1,430,810,624 bytes (1.33GiB) |
| Maximum GPU utilization | 93% |
| Swap growth | 0 bytes |
| Inkling native decode | about 29–31 tokens/sec |
| Qwen4 native decode | about 48–53 tokens/sec |
| Concurrent two-model requests | 76.36 seconds; replacements, not dual residency |

These rates exclude model loading. End-to-end requests were much slower:
Inkling about 25–27 seconds; Qwen about 50 seconds after a prior load and
173.6 seconds on its first tested request. Alternating models reloaded them;
those requests must not be labelled warm inference. Native speculative draft
and acceptance counters were present for both models. This does not establish
an optimization speedup versus disabled speculation.

**The original single-runtime simultaneous residency test failed.** The native server reports the previous
model as `Stopped`, reason `replacement`, whenever the other loads. This also
happens with direct native API requests, bypassing llama-swap. Both pinned
0.3.23 and inspected 0.3.25 source define a singleton residency actor with a
single Ready payload:
https://github.com/magnitudedev/magnitude/blob/3fbd80ca2c78e5061b095a500c72466398243fed/inference/service/server/src/residency/mod.rs
https://github.com/magnitudedev/magnitude/blob/d732395002ec400fcaace34d5ada23d726f6d81a/inference/service/server/src/residency/mod.rs



Evidence: `benchmarks/2026-12-10-memory-cap-correction.json`; private raw
allocations/timings are in `.oracle/benchmarks/gpu-pair-64k.json`.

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



Sources for allocation distinctions:
https://rocm.docs.amd.com/projects/HIP/en/latest/how-to/hip_runtime_api/memory_management.html
https://rocm.docs.amd.com/projects/HIP/en/latest/how-to/hip_runtime_api/memory_management/host_memory.html

Next: verify actual multi-model/multi-context support, shared weight residency,
KV precision and prefill peaks; then benchmark the GPU-first profiles before
choosing any BIOS/TTM change. No automatic filesystem-wide swap expansion is
configured or authorized by this planning document.
