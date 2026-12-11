# Oracle of Prague

Turnkey installation in progress. **The requested AI platform is not installed.**
Measured results and blockers: [validation](docs/VALIDATION.md).
Current state and local terminal instructions: [handoff](docs/HANDOFF.md).
Stock Magnitude updates: [upgrade instructions](docs/MAGNITUDE-UPGRADES.md).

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

Monitor every registered model without sending prompts: `./scripts/model-status.py --watch`. See [model status](docs/MODEL-STATUS.md).
