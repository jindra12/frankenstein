# Router startup recovery — 2026-12-18

The server log records an orderly router stop at 21:42:59 UTC and shutdown at
21:43:02 UTC. Subsequent starts failed in `prepare-gpu-switch-startup.py` with
`OSError: [Errno 98] Address already in use`. Systemd retried three times, then
refused further automatic starts. No running Gufo container or listener on 10110
remained when investigated. No GPU fault or OOM event appeared in the inspected
kernel log window. The initiating caller of the restart was not identified.

The startup guard used a temporary TCP bind without `SO_REUSEADDR`. A recently
closed router connection can leave its local port in TIME_WAIT and make this
check fail even after the listener exits. The exact same error was reproduced
with a real TCP connection on an ephemeral test port. TCP state at the original
failure time was not captured; the logs and deterministic reproduction identify
a restart defect rather than an inference-engine exception.

The guard now sets SO_REUSEADDR, matching normal POSIX listener restart behavior.
It does not set SO_REUSEPORT. A real listener still blocks the guard and prevents
modification of its watched configuration. The existing startup lock is retained.
See [Python socket documentation](https://docs.python.org/3/library/socket.html#example)
for the TIME_WAIT / SO_REUSEADDR behavior.

Validation:

- Before the fix: the recently closed connection regression fails with EADDRINUSE.
- After the fix: restart after TCP close passes, a live listener remains rejected,
  and the configuration preserves reasoning capability declarations.
- The service started successfully. No extra production restart was performed.
- Gufo Qwen returned `Qwen ready` with `reasoning_effort=high`, reasoning content,
  and a normal stop finish reason. Chonk and Inkling stayed unloaded.
- Existing Copilot low/high/max declarations and request parameters were retained.
  No reasoning feature, model, sampler, context size or checkpoint was removed.

Evidence: `benchmarks/router-startup-recovery-2026-12-18.json`.
Regression: `python3 -m unittest discover -s tests -p test_router_startup.py -v`.

Recovery uses the existing `oracle-gateway.service` and pinned runtimes. No new
service, inference gateway, model alias or dependency was introduced.

The documentation index refresh was attempted, but the embedding endpoint was
not listening after the router recovery. Semantic indexing is pending; no extra
model was started solely for indexing. This document is authoritative on disk.
