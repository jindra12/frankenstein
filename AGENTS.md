# Oracle of Prague repository instructions

Read [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) before planning or changing the
installation. It contains the owner's complete initial brief. newer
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
- Songe is an independent learning module with nothing to do with this
  installation, its serving stack or any of my work. Never consider it,
  reference it, analyze it or build on it unless the owner directly and
  explicitly bids so. No exceptions.

Naming convention for model entries (OpenCode and WebUI): "Name [CPU] XXK" where
XX is the actual context size (e.g. "Qwen 64K", "Inkling 256K", "Gemma CPU 8K").

`config/webui-tools/oracle_models.py` is the chat model's capability registry in
WebUI — ALWAYS update it whenever a new chat-level capability is added or changed
(new tool function, version bump in the module docstring), and apply it with
`scripts/configure-webui-chat-media.py`. Native WebUI features alone are not
enough: the chat model can only use what this file exposes as tools.

Delegation policy: CPU models (minicpm5, nanbeige) are subordinate subagents
for simple tasks; call Inkling for reviews. No council orchestration needed.

### Scheduled agent tasks (brief-tasks)
Daily scheduled workers live in `scripts/brief-tasks.py` (registry:
`config/brief-tasks.json`; all times Europe/Prague local). Cron dispatches every
10 min; finished tasks email their full brief to the owner and archive under
~/downloads/briefs/. Manage from console (`./scripts/brief-tasks.py add|list|
edit|remove|run`) or WebUI chat (`brief_tasks(cmd=...)` tool, oracle_models
v1.9.40, via control bridge POST /tasks). Default task: morning-brief 09:30.

### Local mail (any session)
Fully-local Postfix is running: **frankenstein@oracle-prague.tail07fa76.ts.net**
(inbound from any tailnet node on :25; outbound relayed via Brevo, free tier 300 mails/day). Send notifications with `scripts/mail-send.sh <to> <subject> [body-file|-]`;
read received mail with `scripts/mail-read.py list [--unread] | show <id>`; WebUI chat
uses the `send_email` tool. Details + quota rules: `.github/skills/email-notify/`.
Owner directives (2026-12-16): email jindra12.underdark@gmail.com on every meaningful
progress milestone and after deep research / complex tasks / finished animations &
renders; long multi-hour orchestrations send one mail per finished research sub-task.
QUOTA: batch progress into digests, never exceed ~250/day, no trivial-event mails.

### Research & translation specialists (WebUI + agent work)
- Deep research pipeline: **MiroThinker** (`mirothinker`, MiroThinker-1.7-mini-heretic
  i1-Q5_K_M, port 10121). Registered native context 262K; OPERATIONAL INPUT BUDGET
  64K tokens — keep question + gathered material lean, never stuff the whole corpus.
- Translation pipeline: **Hy-MT2** (`hy-mt2`, Hy-MT2-30B-A3B-uncensored-heretic
  i1-Q5_K_M, port 10122). Registered native context 262K; OPERATIONAL INPUT BUDGET
  32K tokens per call — chunk longer texts across calls.
- WebUI exposes both via `run_specialist(task='research'|'translate'|'deep')` in oracle_models,
  which enforces these budgets by truncation; deep-research asks route there, not to a
  single web_search hit. Task 'deep' spawns a headless copilot research session (via the
  control bridge `/deep-research`) that orchestrates its own investigation and consults
  BOTH specialists as tasks demand. Every run_specialist task kills ComfyUI first to free
  RAM/GPU for the CPU workload.

### My own research-project workflow → lives in the `deep-research` skill
The full console research workflow (coordinator role, research subagent + /research mode,
named CPU specialists with budgets, headless long-running sessions) is maintained in the
repo skill: `.github/skills/deep-research/SKILL.md` (registered as a custom skill
directory, so EVERY copilot session on this server discovers it regardless of cwd).
Key hooks, always in effect:
- MiroThinker synthesis: NEVER hit its raw completions endpoint (returns `<use_mcp_tool>`
  scratchpad XML) — use `/home/jan/frankenstein/scripts/oracle-research.py "<question>"`
  (universal agent-loop runner; kills ComfyUI first; qwen4 synthesis fallback).
- Hy-MT2 translation: router model id `hy-mt2`, 32K-token budget per call, chunk longer texts.
- Coordinator keeps ownership: decomposition, progress on disk, final quality calls.

When told "continue", proceed to the next pending task without asking, unless
a specific question or uncertainty blocks it. Never reboot without approval.

Video/image generation runs are NEVER started without explicit owner permission
in that conversation (owner directive 2026-12-16): every ComfyUI job pins large
amounts of GPU-mapped RAM and blocks the serial render lane. This applies to me
directly too — no "verifying" renders on my own initiative. Before any render:
check `/queue` is empty AND MemAvailable > 20GB; after: kill all pollers/wrappers.

Before choosing a solution that changes a user-visible artifact format or adds
a new tool/runtime outside the established stack, ask for approval first.

Autonomy within approved work (owner directive 2026-12-13): once an approach is
approved, do NOT keep asking permission for each step — proceed until the task
is finished. Routine operational actions that cannot disturb the serving path
to here (e.g. installing pure-additive Python packages into idle pinned
runtimes, deploying approved services on loopback) need no confirmation.
Approval is still mandatory whenever a step touches the model serving stack,
llama-swap config, reboots, or anything that could interrupt the agent's own
session.

When asked how to do something in an app/UI, look up the exact current steps
(web search/docs) instead of giving vague directions. If documentation proves
insufficient or contradictory, go through the actual source code instead of
repeating guesses; never waste the owner's time with unverified speculation.

## Deep research on the hybrid GPU/CPU stack: guidance

**Model rule (owner, 2026-12-18): deep research runs on Qwen (`oracle/qwen4-deep`,
max reasoning) — NEVER Chonk unless the owner explicitly asks for it.**

Model routing (oracle provider via llama-swap/magnitude) is shared by every
session, including the orchestrator itself. Heavy parallel workers compete for
one backend; treat capacity as a first-class constraint, not an afterthought.

Grounding: before any deep-research run (console or WebUI `deep`), search the
local knowledge base — `oracle_rag_search` MCP tool or grep docs/ — for
installation facts; pass that instruction into every worker brief and cite doc
sources in reports. Full workflow: .github/skills/deep-research/SKILL.md.

### Advisor model, not replacement reasoning
- Lightweight CPU models are specialists to consult — translation (hy-mt2),
  deep research synthesis (mirothinker), quick subtasks (MiniCPM5). They extend
  my capabilities; they must never replace the main agent's own planning,
  judgment and synthesis.
- Heavyweight GPU-resident models (Qwen4 — which also serves my own primary
  session — Inkling and Flash Next) are powerful but costly: each occupies a
  shared GPU slot and slows everything else while active. Using them for
  review/adjudication passes is fine, but they must run exclusively (see
  capacity rules below).
- The orchestrator keeps ownership of task decomposition, quality assessment
  and final decisions. Worker sessions start fresh with no shared memory: give
  each a concise, self-contained brief that points to the authoritative
  on-disk documents it must read itself — never inline entire histories or
  repositories into prompts. Sufficient, precise context beats maximal
  context; bloated prompts slow every turn on the shared backend.

### Owner interruption protocol (owner directive 2026-12-16)
When the owner asks "what are you doing?" / "explain", STOP all in-flight
work IMMEDIATELY and answer first — top priority, always, no exceptions.
Answer with: what task, which files/processes touched, current state
(working/broken/committed), next step. Never keep tool-calling while an
answer is owed. Corollary learned the hard way: never fire blind bulk
find-replaces across a live config file — edit each site individually and
verify syntax after every batch.

### Capacity and parallelism rules
- **"Clear/shut down the GPU/RAM" means CLEAN IT UP, immediately** (owner
  directive 2026-12-15): no ComfyUI runs left "to finish", nothing "just
  waiting". Kill it all and free the memory. Use the repo scripts:
  - `scripts/model-status.py` — read-only state of every runtime.
  - `scripts/clear-queue.sh` — owner shutdown/reset for all models
    (no args = full `--reset-runtime`).
  - `scripts/restart-inference.py` — restart the inference stack.
  - `scripts/comfyui-kill.sh` — emergency button: stops oracle-comfyui,
    kills every render/poller/orphan, wipes the queue, releases GPU RAM.
    Bring it back with `scripts/comfyui-start.sh` (waits for API readiness).
  When the owner says shut down, run these and kill any process eating RAM
  that belongs to my work — gufo/Qwen4 (the serving path) excepted unless
  explicitly ordered.
- NEVER restart a stopped service/process without explicit owner approval
  (owner directive 2026-12-15). Killed means stays killed until the owner
  says bring it back. This includes ComfyUI after an emergency shutdown,
  crashed services, anything. State the situation and wait.
- OS load averages can look idle while the serving queue is saturated; judge
  health by actual generation latency and tools/model-status.py signals, not
  uptime.
- GPU-resident heavyweight models (Inkling, Qwen4, Flash Next) share limited
  GPU slots: never run them concurrently with each other or alongside heavy
  main-session work. Before invoking a heavyweight model for a review pass,
  pipe down — let active generations finish and avoid starting new ones — so
  its loading and serving get exclusive capacity. Never parallelize work that
  runs through them.
- Default to sequential or at most two concurrent lightweight/CPU-model
  workers. Ramp up in stages: launch one worker, observe its generation speed
  and error rate, then scale only if the backend stays healthy.
- ComfyUI/video rendering is ABSOLUTELY SERIAL on this box (owner directive
  2026-12-15): exactly ONE render job at a time, never a second one until the
  first has produced its output file. The iGPU takes VRAM out of system RAM —
  `free` showing ~100GB "used" with low process RSS is normal GPU pinning;
  a dual-expert Wan pass + resident Qwen4 leaves almost nothing for anything
  else, and overloading crashes ComfyUI/gufo. Before submitting any render:
  check `/queue` is empty AND MemAvailable is sane (>20GB). After the job
  finishes: kill every poller/wrapper/nohup process it spawned — no orphans,
  ever.
- Long sessions snowball: contexts grow, each turn gets slower, and failures
  compound. Prefer fresh, focused sessions with concise briefs over resuming
  very large ones; offload findings to disk as work progresses.

### Durable storage
- /tmp is volatile (tmpfs on this machine): nothing needed across sessions or
  days may live there. Long-lived artifacts — cloned repositories, research
  data, deep-research documents — belong in ~/downloads on persistent disk.
  Reserve /tmp/opencode for ephemeral scratch only, and move anything that
  proves long-lived there promptly.

### Persistent knowledge: local RAG
- Where to find it: the official Qdrant vector store runs loopback-only at
  http://127.0.0.1:6333 with the `oracle-docs` collection, embedding the
  markdown knowledge base under docs/ (installation state, model documentation,
  checkpoints, decisions). Semantic search is powered by the oracle-embedding
  model served through the local router.
- Keeping it current: scripts/rag-index.py incrementally indexes docs/*.md
  (tracked by modification time). After changing any doc, re-run it so the
  searchable memory stays truthful. Never index credentials or private
  histories into it.
- Consultation material: before planning, deciding or answering questions
  about this installation, consult the indexed docs (and their sources)
  instead of re-deriving knowledge from scratch or guessing. Preferred path:
  the `oracle_rag_search` MCP tool (server `oracle-rag`; loopback stdio via
  scripts/oracle-rag-mcp.py, tailnet HTTP at :8445/mcp) — search-first, then
  cite the returned doc paths. config/copilot-instructions/oracle-rag.instructions.md
  enforces this for every session on machines that installed it.
- Context relief: do not carry bulky persistent knowledge inside a session —
  it lives in docs/ and RAG; retrieve only what the current task needs and
  keep sessions lean.
- Improvement after correction: when the owner corrects me, persist the
  lesson — update the relevant doc under docs/ (then re-index) so corrections
  survive across sessions and are never repeated.

### Worker discipline (build into every worker brief)
- Write results incrementally in small steps — never attempt one huge output
  document; degenerate length-truncated responses cause session failures.
- Keep responses tool-focused and concise; assemble final artifacts from
  scratch files with small scripts rather than long single messages.
- Never touch git, the serving stack, or tasks belonging to other batches.

### Owner approvals
Any change to parallelism strategy, worker concurrency limits, or additions of
new worker runtimes requires owner approval before overnight autonomous runs.

### Task completion directive (owner, 2026-12-13)
When running deep-research/batch tasks,
ALWAYS pick up the next available task and keep going until the whole
job is fully done. Never stop after finishing only a portion of the work — not
after a batch, a round or any sub-goal. Continue through every remaining task
(claims renewals, reviews, adjudications, integration) until nothing pending
remains; only pause if genuinely blocked or owner approval is mandatory.

## Investigation discipline (owner, 2026-12-14)
- When in doubt, ALWAYS go online and read the authoritative documentation/source
  FIRST, then implement exactly the recommended way. Only after the documented
  approach demonstrably fails, fall back to own experimentation.
- Use the dedicated search tools for code/GitHub (lexical_code_search,
  semantic_code_search) and the research agent / web_fetch for docs — do not
  blindly hit Google/DuckDuckGo HTML endpoints; go straight to canonical sources
  (FFmpeg/ComfyUI/etc. repos, official docs, GitHub issues).

## Commit trailers (owner, 2026-12-14)
Do NOT use the "Co-authored-by: Copilot" trailer — sessions run on Qwen.
Use `Co-authored-by: Qwen 256K <noreply@oracle-prague.tail07fa76.ts.net>`.
