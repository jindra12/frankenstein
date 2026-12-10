# Oracle of Prague repository instructions

Read [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) before planning or changing the
installation. It contains the owner's complete initial brief. Read
[docs/DECISIONS.md](docs/DECISIONS.md) for subsequent owner decisions; newer
explicit conversation instructions take precedence.

Keep working against the full brief. Track actual implementation and pending
work in `config/components.json`, with evidence in `benchmarks/` and `docs/`.
Do not mark a component complete from a successful download or running process.
Validate actual functionality and record incompatible/unavailable items.

Use maintained runtimes, applications and integration tools. Do not introduce
custom gateways or replacement apps. Keep installation modules executable,
idempotent, pinned, hardware-aware and registered in dependency order. Commit
successfully validated modules independently. Never commit credentials, private
histories or model weights.

Preserve 20GB operational RAM headroom, 20% SSD free space, existing SSH access
and the T-Mobile router configuration. Do not reboot without owner approval.
