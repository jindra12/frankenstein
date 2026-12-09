# Oracle of Prague

Turnkey installation in progress. **The requested AI platform is not installed.**
Measured results and blockers: [validation](docs/VALIDATION.md).

Power-cycle requirement: every installed interface, API, model registry, cache,
agent and supporting service must start unattended and recover automatically.
All startup settings must be scripted here. Model availability means on-demand
loading with resource admission; it does not mean every weight and context stays
resident. A component is not turnkey-complete until startup and recovery checks
have passed. No reboot is triggered automatically during installation.

```bash
./install.sh list
./install.sh preflight
./install.sh resources
./install.sh magnitude
./install.sh --resume all
./install.sh status
```

Modules run in dependency order. Success checkpoints require passing verification.
Resume re-runs idempotent modules to detect drift. Logs, binaries, weights,
histories and credentials are excluded from Git. No models are substituted.
`all` exits nonzero while any requested deployment component remains incomplete.

Bootstrap: Linux, Python 3.11+, Bash, curl, tar and flock. Run as your regular user.
Reserve 20,000,000,000 bytes operational RAM and 20% free target filesystem space.
Shared CPU/GPU/NPU memory counts once; swap is not inference RAM. Context sizes
are unvalidated targets. See [rollback](docs/ROLLBACK.md).
