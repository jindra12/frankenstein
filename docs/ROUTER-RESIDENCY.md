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
