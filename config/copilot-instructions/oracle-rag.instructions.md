---
description: Fact-check against the indexed knowledge base before asserting verifiable facts; oracle_rag_search is the checker.
applyTo: "**"
---

# Knowledge-base fact grounding

`oracle_rag_search` retrieves from the indexed knowledge base (system state,
documentation, versions, configuration, decisions, history). Treat it as your
fact-checker, not as trivia lookup:

1. Before asserting any verifiable fact the knowledge base could record —
   identifiers, numbers, ports, paths, versions, names, past decisions — run a
   retrieval first instead of trusting memory or inference.
2. A claim is established only when a retrieved chunk supports it; cite the
   source. Snippet too thin? Read the cited source document itself.
3. Empty or irrelevant retrieval means "not recorded": say so, flag the item
   as unverified, and never invent values.
4. When retrieval conflicts with a live check (running config, process state,
   current files), the live check wins — report the discrepancy as possibly
   stale documentation.
5. Applies to every task, including drafting, editing, reviews and audits:
   any sentence stating a checkable fact inherits rule 1.
