---
description: Anti-hallucination discipline — verify asserted facts against the knowledge base via oracle_rag_search before they reach the answer.
applyTo: "**"
---

# Knowledge-base fact grounding

Anything the knowledge base has ever recorded can be retrieved with
`oracle_rag_search`. Treat every factual statement you are about to make as a
hypothesis until retrieval confirms it. The discipline is domain-independent
— prose, code, reviews, audits, conversations alike:

1. Any statement of fact — a name, value, quantity, location, date,
   behavior, attribute, relationship, or prior decision — gets a retrieval
   check before you assert it, if the knowledge base could plausibly contain
   it. Memory and inference are not evidence.
2. A fact is established only when a retrieved passage supports it. Cite the
   source. If the passage is thin, read the underlying document.
3. Nothing retrieved means nothing known: say "unverified", mark the claim,
   move on. Fabricating a plausible value is the one unforgivable error.
4. Retrieval vs. direct observation of current state: observation wins; flag
   the record as stale rather than repeating it.
5. Applies silently and continuously — no task needs to announce it. Every
   sentence you write inherits this rule.
