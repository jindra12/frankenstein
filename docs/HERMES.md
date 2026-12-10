# Hermes Agent

Official Hermes Agent 1.0.0 is installed from NousResearch/hermes-agent commit
`2e0157dd930767521e3f9ed1a7f61a7b59a0576d`. The source archive is checksum
locked in `config/hermes.lock.json`. Python 3.14.4 uses the upstream frozen
`uv.lock`, the `all` extra and no development groups, through pinned uv 0.13.13.
The runtime, sessions, memories, skills and caches persist privately under
`.oracle/`. No replacement agent application is implemented.

From the Oracle repository, start the official terminal interface with:

```bash
./scripts/hermes.sh chat
```

This works on the Oracle host. Local client OpenCode setup is a separate workflow
in [ACCESS.md](ACCESS.md). Hermes's native API is loopback-only at port 10120,
with a generated private key in `.oracle/secrets/hermes-api-key`. No key is
committed or printed. The dedicated `oracle-hermes.service` is enabled at boot and passed a real API
inference request after installation. WebUI integration remains separate; a
physical cold power-cycle has not been performed.

The configured provider uses the existing local model router, with no configured
cloud inference fallback. The default model is Inkling. Supported native file
and web tools were executed successfully: a generated file marker was read
correctly, and local SearXNG returned the official repository URL. A native API
request also completed; unauthenticated discovery was rejected with HTTP 401.
See [the functional report](../benchmarks/2026-12-10-hermes-functional.json).

Hermes normally supplies a default reasoning level to custom providers. Sending
an explicit reasoning level alongside Magnitude's thinking toggle caused HTTP
400. Explicit native capability overrides suppress that field for the GPU/CPU
chat models, retaining low reasoning for the NPU advisor. These metadata entries
control request parameters; they do not prove complete context-window tests.

The maintained filesystem MCP integration also passed discovery, description
and actual reading through Hermes. See [MCP-FILESYSTEM.md](MCP-FILESYSTEM.md).

The native `oracle-council` Mixture of Agents preset names four independent
advisors: Inkling/GPU, Qwen4/GPU, MiniCPM5/CPU and GPT-OSS/NPU. Flash Next/GPU is
the aggregator. The existing router admits/evicts runtimes under its RAM and
processor limits; this does not promise simultaneous residency. The preset is
configured but full council, adversarial debate and escalation tests remain
pending. Do not equate preset discovery with a verified council workflow.

Memory and skill writes require approval. Sensitive unattended operations are
denied by default; lazy package installs are disabled. Original model weights
are unchanged. Learning, poisoning safeguards and distillation are not yet
validated.

The upstream runtime detects its linked SQLite version and uses DELETE journal
mode rather than vulnerable WAL mode. The warning is retained; the frozen
runtime has not been silently upgraded or patched.

Rollback: stop/disable the dedicated Hermes unit if installed, retain
`.oracle/hermes` and `.oracle/secrets/hermes-api-key`, and restore a selected
configuration backup from `.oracle/hermes/backups`. Remove its WebUI provider
connection only after backing up WebUI configuration. Other inference services
and histories are independent.
