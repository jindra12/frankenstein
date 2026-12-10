# Unattended startup and private access

The owner successfully deployed the maintained runtime migration and private
interfaces on 2026-12-10. Normal use requires no physical login or startup
commands. See [ACCESS.md](ACCESS.md) for client installation, addresses,
credentials and terminal commands.

| Enabled unit | Function | Private endpoint |
|---|---|---|
| oracle-gateway | Official llama-swap v280, private tailnet API and on-demand runtimes | 127.0.0.1:10110/v1 |
| oracle-private-network | Persistent userspace Tailscale | Private tailnet |
| oracle-opencode | Official OpenCode 2.5.1 | 127.0.0.1:4096; private HTTPS 8443 |
| oracle-webui | Official Open WebUI v0.14.0, persistent accounts/history | 127.0.0.1:3000; private HTTPS 443 |
| oracle-search | Official SearXNG, pinned container digest | 127.0.0.1:8888 |
| docker / containerd | Container lifecycle | Local sockets |

A cold boot or physical power-cycle test has **not** been performed. Do not
reboot without owner approval. Process health alone is not model readiness.

## Reproduce the configuration

Run `sudo ./scripts/core-startup-setup.sh` from the repository after installing
its pinned dependencies and model artifacts. It generates the upstream router
and OpenCode configurations, installs/verifies systemd units, enables user
lingering for Magnitude, deploys SearXNG and WebUI, and configures private HTTPS.
Each component also has an individual module in `install.sh`.

The first Tailscale sign-in and account-level HTTPS approval were completed by
the owner. These operations are not repeated on every boot. Credentials, JWT
secrets, model registrations, histories, caches and weights persist under the
ignored `.oracle` directory. Search configuration/cache lives under
`/var/lib/oracle/searxng`; deployed root-owned configuration lives in `/etc/oracle`.
Back up these private paths separately from Git.

## On-demand model startup

The old standalone oracle-magnitude, oracle-minicpm5, oracle-gpt-oss and
oracle-embeddings units are stopped and disabled. The maintained llama-swap
process launches their native runtimes as unprivileged child processes when
requested, propagating render/video membership and unlimited memlock. Startup hooks request Inkling and Qwen4; bonus models load on demand. This
avoids loading every model at boot. Its capacity router permits two GPU runtimes: an isolated official Inkling
profile and the original Qwen4/Flash Next profile, plus a conservative host-RAM budget; model TTLs allow idle
process eviction. Context restoration and an agent-accessible model-management
MCP remain unfinished.

The current BIOS reservation leaves Linux about 61GiB. Router RAM capacity is
39GiB, after reserving 20GB operational headroom and 4GB for the OS/interfaces.
GPU host costs are 10GiB for Inkling and 22GiB for Qwen4, CPU MiniCPM5 23GiB, NPU GPT-OSS 27GiB and
embeddings 3GiB. Inkling and GPT-OSS remained resident together through sequential and concurrent
inference after correcting Inkling's excessive prior 22GiB host estimate. Minimum
available RAM was 39.44GB, warm Inkling latency was 0.39–0.41s, and both
runtime processes remained ready. This short test does not certify full-context
peaks. Larger combinations still require admission/eviction, and budgets must be
remeasured after any BIOS memory change.

`oracle-ai.slice` is now accounting-only: MemoryHigh, MemoryMax and
MemorySwapMax are infinity. The earlier approximately 39GiB aggregate hard cap
and swap prohibition were errors and were removed using
`scripts/memory-accounting-setup.sh`. Fresh service deployment uses
`config/systemd/oracle-ai.slice` so it cannot silently restore that cap.
Admission still checks real 20GB RAM headroom and 20% SSD free space. The router's
39GiB host-cost pool is separate from total GPU memory. Two isolated native GPU profiles passed actual simultaneous Vulkan inference.
Full 512K deep windows plus independent 64K conversations remain unvalidated.
See `GPU-MEMORY-PLAN.md` for measured allocation and remaining constraints.

Magnitude needs the user service manager even in foreground mode. The service
and launchers set XDG_RUNTIME_DIR and DBUS_SESSION_BUS_ADDRESS and enable user
lingering, preserving startup without an interactive login. FastFlowLM inherits
LimitMEMLOCK=infinity. Runtimes bind loopback only.

## Interfaces and network

WebUI runs as a nonroot user with persistent data, writable static assets,
explicit private CORS origins, dropped capabilities and a digest-pinned image.
Its BGE-M3 dense embedding route and Unicode Markdown upload indexing passed.
The native file tool defaults to 50,000 characters per page; larger documents
require pagination. Assistant model/tool authoring is disabled by default after
removing the unwanted Prague Weather model. Owner Workspace administration is
retained.

OpenCode uses its official local provider configuration and persistent sessions,
with the API key read from a private file. The SHA-256 Git snapshot cache was
repaired using standard Git commands; both real inference and a snapshot-bearing
session passed. Five Codex histories were migrated with maintained session-migrate and the native importer, with visible-text preservation and synthetic continuation verified. IDE/ACP validation remains pending.

SearXNG returned real public search results before its standard WebUI connection
was enabled. WebUI search discovery/execution must also be tested; a healthy
search API alone does not prove a model will invoke it.

Tailscale Serve exposes WebUI on private HTTPS 443 and OpenCode on 8443; Funnel
is disabled. Existing SSH and router settings are preserved. Tailscale uses
hosted coordination: this is the owner-approved alternative to the original
fully self-hosted WireGuard requirement. Independent per-peer preshared keys
have not been implemented.

## Diagnosis and rollback

Check `systemctl status oracle-gateway oracle-opencode oracle-webui
oracle-private-network oracle-search --no-pager`, then run the corresponding
functional validation modules. Never print API keys into logs. A narrow polkit
policy permits the owner to start/stop/restart only the dedicated Oracle units.

Before the router migration, old unit files were backed up under
`/var/lib/oracle/backups/pre-llama-swap`. To roll back, first stop the maintained
router so it releases native runtime ports, then restore the required unit
files and daemon-reload. Do not enable all old model units simultaneously: their
combined allocations can violate the operational headroom. The removed custom
Python gateway is not required for current operation and should not be restored.

Stop/disable only the corresponding Oracle units when removing a component.
Preserve webui-data, opencode, model artifacts and secrets. Do not delete data
volumes when removing containers. Removing private Serve rules does not alter
SSH or router rules. Ubuntu xfs_scrub CPUAccounting warnings seen during unit
verification did not reject Oracle units.

## Local clients and API authentication

The owner requested Tailscale device/SSO authentication instead of another API
password. The router binds only loopback; private Serve forwards HTTPS 8444 to
it. Funnel remains disabled. Connected peers were verified to belong to the
same owner. No API key is required from tailnet clients. The optional server
OpenCode web interface still uses its native application authentication; local
OpenCode clients do not connect to that interface and need no such credential.

Use native `opencode auth login` once, then plain `opencode`, as described in ACCESS.md. An
isolated local-client test proved native file reads occur in the local working
directory, with only model requests sent to Oracle. The private configuration
and installer downloads were verified. A separate fresh-device package installation remains pending.

Hermes now has its own enabled `oracle-hermes.service`, running as the owner in
the protected AI slice with automatic restart. Its native health check and an
actual model response passed after unit installation. This adds service-level
readiness evidence; it does not replace the pending physical cold-boot test.
