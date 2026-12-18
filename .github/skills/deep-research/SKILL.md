---
name: deep-research
description: Deep research workflow on the Oracle of Prague box — coordinate investigations with a research subagent using /research mode plus the named CPU specialists (MiroThinker for synthesis via scripts/oracle-research.py, Hy-MT2 for translation). Use when asked for deep research, thorough investigated answers, or research projects.
---

# Deep research (Oracle of Prague)

Use when the owner asks for deep research / a thorough investigated answer beyond a simple lookup, or a research project. The coordinator keeps ownership: decomposition, progress tracking on disk, final quality decisions.

**Model rule (owner, 2026-12-18): deep research runs on Qwen (`oracle/qwen4-deep`, max reasoning) — never Chonk unless the owner explicitly asks for it.**

## Reasoning policy (owner, 2026-12-17)

Deep research uses **max** reasoning for its coordinator and reasoning-capable
Copilot subagents. Start headless research through `scripts/run-deep-research.sh`
with `-p "<brief>"`; this passes `--reasoning-effort max` and uses the dedicated
research settings profile from `config/deep-research.settings.json`. It keeps
ordinary chat's low default unchanged. The WebUI `/deep-research` bridge invokes
the same launcher. Do not silently downgrade workers to low/medium. This does
not change worker concurrency or add runtimes. Native CPU specialists retain
model-specific reasoning; a selectable effort level is not claimed where their
runtime has no such control.

## Console session (any copilot instance on this server)

0. **Ground locally first.** Before any web research, search the local knowledge base: the `oracle_rag_search` MCP tool (Qdrant `oracle-docs`, embeddings of docs/) or plain `grep -rn docs/`. Everything about this installation — models, ports, versions, past decisions — is there; cite doc sources and say "not recorded" when retrieval is empty. Brief every worker with the same instruction.
1. Spawn a **research subagent** (separate context) so heavy browsing never pollutes the coordinator window. Give it a concise, self-contained brief pointing at this file's paths.
2. The subagent investigates with its own `/research`-style capability and consults the CPU specialists concretely:
   - **Synthesis (MiroThinker-1.7-mini)** — always via the universal runner, never raw completions (raw ones return its `<use_mcp_tool>` scratchpad XML):
     ```bash
     /home/jan/frankenstein/scripts/oracle-research.py "<question + gathered notes>" [--rounds N] [--keep-comfy]
     ```
     Kills ComfyUI first by default (CPU workload needs RAM/GPU); use `--keep-comfy` only if a render is mid-flight and the owner approved sharing. Operational input budget: 64K tokens — keep prompts lean.
   - **Translation (Hy-MT2-30B-A3B)** — `POST http://127.0.0.1:10110/v1/chat/completions` with `"model": "hy-mt2"`; translate any foreign-language sources/quotes. Budget 32K tokens per call — chunk longer texts.
3. Multi-hour/multi-artifact projects: spawn headless sessions (`scripts/run-deep-research.sh -p "<brief>" --allow-all`, cwd ~/frankenstein), one per sub-question, findings written to disk incrementally (`~/downloads` for long-lived artifacts). Only final reports return to the coordinator.
4. **Unload the CPU specialists when finished** — they must NOT stay resident after the research is done:
   - **MiroThinker** (llama-server, port 10121): `pkill -f "port 10121"` or kill its PID.
   - **Hy-MT2** (llama-server, port 10122): `pkill -f "port 10122"` or kill its PID.
   Do this as the last step of every deep-research/translation task; verify with `python3 scripts/model-status.py | grep -iE "mirothinker|hy-mt2"`.

## WebUI chat

The `run_specialist(task='research'|'translate'|'deep')` tool mirrors this pipeline (same budgets, enforced by truncation; `deep` spawns a headless copilot research session via the control bridge).

## Rules

- Workers ground locally first (`oracle_rag_search` / grep docs/) before web research; cite doc sources, admit empty retrieval instead of guessing.
- Workers write results incrementally in small steps; assemble final artifacts with small scripts, not one huge message.
- Long-lived artifacts live on persistent disk (~/downloads), not /tmp.
- Never run heavyweight GPU models concurrently; route reviews to Inkling exclusively.

## Remote machines (any tailnet copilot without this checkout)

Everything above describing localhost ports (`:10110`, `:10121`, `:10122`) and
box-only scripts runs **on the Oracle box** — you do NOT have llama-swap,
MiroThinker or Hy-MT2 processes locally, and that is expected. The models are
available to you *through Copilot itself*: your `oracle` provider exposes every
wire model, so never curl raw endpoints — just use the models:

| Box-internal | You use instead (inside Copilot) |
|---|---|
| MiroThinker synthesis (`scripts/oracle-research.py`, `:10121`) | run the synthesis on model `mirothinker`: start a session/subagent with `copilot --model oracle/mirothinker -p "<question + gathered notes>"`, or `/model` switch in-session |
| Hy-MT2 translation (`:10122`) | same pattern with `oracle/hy-mt2` |
| Qdrant RAG MCP (`:8451` / `:6333`) | the registered `oracle-rag` MCP server → `oracle_rag_search` tool |

Hard input budgets still apply: mirothinker 64K tokens, hy-mt2 32K per call —
keep prompts lean, excess gets truncated. MiroThinker's raw output can contain
`<use_mcp_tool>` scratchpad XML; ask for prose. Delegate heavy synthesis to
these models via subagents (`--model oracle/mirothinker`) so their long output
never pollutes your coordinator context. Unloading specialists after runs is
the box coordinator's job (WebUI deep runs handle it). Never report "CPU
integration unavailable" just because nothing runs on your local ports.
