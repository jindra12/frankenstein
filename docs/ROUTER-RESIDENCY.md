# GPU residency protection

The former llama-swap capacity router used `evict_cost=1000` for each primary
GPU model. That is a preference, not a residency guarantee. Real logs showed
MiniCPM5 evicting Qwen at 15:52 and 16:13 UTC, and Qwen evicting GPT-OSS. Repeated
requests could therefore cause cold loads and stalled conversations even with
available physical RAM. It was not a validated four-model concurrent setup.

The active policy uses upstream llama-swap v280 **group** routing:

- Inkling: persistent, non-exclusive, its own runtime group.
- Qwen and Flash Next: persistent, non-exclusive group with internal swapping,
  because they share the primary Magnitude owner. Selecting Flash still replaces
  Qwen intentionally; CPU/NPU requests cannot do so.
- CPU/NPU bonus models: non-exclusive group with internal swapping. They retain
  the previous one-at-a-time admission behavior, without evicting GPU owners.
- Embeddings: persistent support group.

No cgroup RAM or swap caps were reintroduced. Every model launcher retains its
real `MemAvailable` admission check and 20GB operational reserve. The CPU/NPU
launch allowances are currently 24GB and 28GB respectively; combined with the
20GB reserve their peak allowances exceed the 65.96GB Linux-visible host RAM.
Those are conservative allowances, not a completed concurrent allocation
benchmark. CPU/NPU coexistence requires actual measurements before enabling it.
The firmware still reserves 64GiB separately for the GPU; no BIOS/TTM changes
or reboot occurred.

At 16:36 UTC the migration waited for an empty native in-flight snapshot before
stopping the router, saving its config, applying a validated staged config and
starting it again. This one controlled migration reloads models; it is distinct
from routine CPU/NPU-triggered evictions, which the new groups prevent.
`scripts/apply-router-config.py` implements the reusable idle-window procedure.
Backups are private under `.oracle/backups/router/`.

After migration GPT-OSS returned a valid answer in 20.60 seconds including its
startup/request overhead, decoding at about 19 tokens/s. Native Ready instance
identifiers for both GPU models stayed unchanged during that test. The exact
private HTTPS Qwen endpoint also returned HTTP 200. See
[functional evidence](../benchmarks/2026-12-10-protected-gpu-groups.json).

Persistent groups protect the router-owned processes. They do not prove that
Magnitude will retain every independent KV cache indefinitely. Full simultaneous
64K plus 512K contexts for each GPU model remain a separate required benchmark.
Conversation histories persist in WebUI/OpenCode even if a runtime reclaims a
prefix cache; cache loss can require expensive prompt processing again.

Rollback: generate/validate the previous config saved under `.oracle/backups/router`
and apply it using the same idle-window helper. Restoring the previous capacity
policy restores its observed eviction behavior as well.

Sources: [upstream routing semantics](https://github.com/mostlygeek/llama-swap/blob/v280/docs/kb/guides/routing/groups-and-matrix.md),
[group eviction implementation](https://github.com/mostlygeek/llama-swap/blob/v280/internal/router/group.go).
