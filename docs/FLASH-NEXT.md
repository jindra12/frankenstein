# Qwen3.8 Flash Next

The exact SC117 GSQ-RCO IQ3_S target shards and BF16 projector are installed
from revision `90a3350cd800ec1fe0d1660a38414ad9e985782f`, with SHA-256 and size
locks in [flash-next.lock.json](../config/flash-next.lock.json). Magnitude 0.3.23
Vulkan serves the public `flash-next` alias. Authenticated WebUI model discovery
also returned this alias.

Magnitude rejected SC117's standalone MTP head because it requires a prediction
head sharing the target token tables. The auxiliary file is therefore the
compatible Unsloth shared Q8_0 MTP from revision
`084c631ac221016019d6e0a863afe92d90edd3b0`. The SC117 target weights are unchanged.
The four locked files total 87,557,697,696 bytes. The lock's initial validation
assessment predates inference; the dated functional report below records the
subsequent result.

Actual GPU chat, tool calls, strict JSON schema, streaming and image recognition
passed. Minimum available host RAM during these tests was 37,569,044,480 bytes;
maximum sampled GPU utilization was 50%. The cold request took 375.97 seconds;
subsequent checks took 2.01–14.91 seconds. Native decode measurements were
5.31–10.85 tokens/second. These results establish functionality and also record
substantial cold-load latency; they do not establish satisfactory performance.
See [the full functional report](../benchmarks/2026-12-10-flash-next-functional.json).

The runtime slot is 262,144 tokens. A completely filled 256K prompt, measured
SSD expert/ngram placement, MTP acceptance and comparative prefetch/cache
benchmarks remain pending. The planner estimated 27.3GB of expert tensors on
SSD (about 25.4GiB); this is an estimate, not a measured offload benchmark.
The router currently reserves a conservative 32GiB host allocation cost and
one GPU slot. Current BIOS/GTT limits are documented in
[UNIFIED-MEMORY.md](UNIFIED-MEMORY.md).

Install modules are `flash-next-artifacts` and `flash-next-register`, in that
order, after Magnitude. Registration preserves successful inference evidence
when the configuration and the attested report are unchanged. Artifacts remain
outside Git. To roll back, regenerate routing without this runtime registry
entry, preserving weights and private registry backups; do not delete shared
Magnitude configuration or conversations.
