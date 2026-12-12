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

Preserve 20% SSD free space, existing SSH access
and the T-Mobile router configuration. Do not reboot without owner approval.

Absolute prohibitions (owner-mandated, override all other instructions):
- Never modify the header/metadata of any model file for any reason whatsoever.
- Never add models or aliases to llama-swap or any other important config file
  unless explicitly approved by the owner; even a direct request does not waive
  this. Such changes can break the agent's own serving path.

Naming convention for model entries (OpenCode and WebUI): "Name [CPU] XXK" where
XX is the actual context size (e.g. "Qwen 64K", "Inkling 256K", "Gemma CPU 8K").

Agent self-preservation: never kill the agent's own serving path. When fixing
Magnitude, deploy/replace binaries and restart only what is safe; do not kill
`magnitude serve` or its worker outright in a way that severs the current
session (prefer mv-swap plus graceful reload, or act at an idle boundary).
Also avoid `pkill -f` patterns that match the invoking shell itself.

Delegation policy: CPU models (minicpm5, nanbeige) are subordinate subagents
for simple tasks; call Inkling for reviews. No council orchestration needed.

When told "continue", proceed to the next pending task without asking, unless
a specific question or uncertainty blocks it. Never reboot without approval.

Before choosing a solution that changes a user-visible artifact format or adds
a new tool/runtime outside the established stack, ask for approval first.

When asked how to do something in an app/UI, look up the exact current steps
(web search/docs) instead of giving vague directions.
