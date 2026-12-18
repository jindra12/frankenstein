---
description: Deep research availability — use the deep-research skill workflow for thorough investigated answers.
applyTo: "**"
---

# Deep research awareness

Model rule (owner, 2026-12-18): deep research runs on Qwen (`oracle/qwen4-deep`,
max reasoning) — never Chonk unless the owner explicitly asks for it.

A full deep-research pipeline exists on the Oracle box and is available to
every copilot here: the `deep-research` skill (`~/.copilot/skills/deep-research/`,
repo copy in `.github/skills/deep-research/`). When a request needs a thorough,
investigated answer beyond a simple lookup — multi-part questions, current
facts, anything requiring source verification — follow that skill's workflow:
decompose, delegate to a fresh research subagent, ground facts via
`oracle_rag_search` before web research, consult the CPU specialists
(MiroThinker synthesis, Hy-MT2 translation), write findings to disk
incrementally, and deliver one sourced report. See the "Remote machines"
section of the skill if you are not on the box itself.