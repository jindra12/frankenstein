---
description: Ground every answer about the Oracle of Prague installation in the RAG knowledge base before responding.
applyTo: "**"
---

# Oracle Docs grounding (mandatory search-first)

The `oracle_rag_search` tool (MCP server `oracle-rag`) performs semantic
search over the Oracle of Prague installation knowledge base: Qdrant
collection `oracle-docs`, embedding all of `docs/` — model documentation,
runtime versions, ports, service topology, checkpoints, and owner decisions.

Rules for every session, regardless of which oracle model you are:

1. Before answering any question or making any decision about this
   installation — model names, quantizations, ports, services, versions,
   file paths, past decisions — call `oracle_rag_search` FIRST.
2. Ground claims in the returned chunks and cite the source doc paths.
3. Read the referenced files under `docs/` directly when the snippet is not
   enough; never paraphrase from memory alone.
4. If retrieval finds nothing relevant, say "not recorded in the knowledge
   base" instead of guessing. Never invent model ids, ports, paths, or
   version numbers.
5. After materially changing any doc under `docs/`, remind the user to run
   `scripts/rag-index.py` so retrieval stays truthful.