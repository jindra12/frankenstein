# GPU residency protection



The active policy uses upstream llama-swap v280 **group** routing:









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

## Qwen4 gufo RAM cache reserve (2026-12-15)

`--cache-ram-reserve-bytes 20000000000` made gufo hard-reject requests with
"the host is N bytes short of its memory reserve; retry once other processes
free memory" whenever free+cached RAM dipped below 20 GB — which ComfyUI video
renders and F5-TTS dubs routinely did while the agent was mid-conversation.
Dropped to 2 GB in scripts/run-qwen-gufo.sh: KV sessions still get their RAM
allocation, disk context cache absorbs overflow, and heavy co-processes no
longer lock the model out. Don't set this above ~4 GB on a box that shares
RAM with render workloads.
