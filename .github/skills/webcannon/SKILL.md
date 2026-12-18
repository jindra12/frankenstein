---
name: webcannon
description: Fire-and-land website pipeline — negotiate a site with the owner, then build it on the jindra12/webcannon-template (rel/<site> branches), develop/test/deploy entirely on Contabo behind nginx, with ComfyUI media subagents. Use when asked to make a website/site/landing page go live ("webcannon it").
---

# Webcannon

Owner-negotiated website launch. Frankenstein (this box) is the brain: negotiation,
text/media subagents, orchestration. **Contabo (`ssh contabo-agent`, root@207.180.231.104)
is the hands: ALL code, yarn installs, builds, and Cypress tests run there, never here.**

## Phase 1 — Negotiate (in chat, no code)
Build it TOGETHER. This is a collaboration, not an order-taking form: bring ideas, ask
sharp questions, push back when something is weak, and do research before and during the
chat. Concretely, every negotiation includes:
- **My input:** concrete creative direction (concept angles, tone, layout personality per
  ANTI-TELLS rule 15), competitor/reference research with real findings, copy drafts,
  color/type direction, and honest opinions on what will land.
- **Questions that matter:** who visits, what action they should take, what makes this
  site memorable, what content/assets already exist.
- **Requests to the owner:** documents, texts, photos, logos, brand material, references
  ("send me X"), anything that would ground the site in reality instead of invention.
- Research facts via `oracle_rag_search`/web as needed; never fabricate stats or claims
  to fill space (ANTI-TELLS 4-5).
Agree with the owner on: purpose, content, look, domain name candidates. One opinionated
design choice per page. Media needs (images/backgrounds/video) get listed; each ComfyUI
render TYPE asks the owner for permission before firing (image gen, video gen, etc. —
separate approvals, per owner rule). No code until the owner says GO.

## Phase 2 — GO: build
0. **Author LOCALLY, execute ON CONTABO.** Write the code in `~/webcannon/<site>` on this
   box (full tooling: editors, grep, fast iteration). Git is the transport: commit and push
   `rel/<site>`, then `git pull` on Contabo — there you run EVERYTHING that executes the code:
   `yarn install`, `next build`, `yarn lint`, and all Cypress runs. Never rsync-and-pray;
   the pushed branch is the single source of truth both boxes share.
1. Template: `jindra12/webcannon-template` (public). New site = branch `rel/<site>` off main.
2. Read the template's **AGENTS.md FIRST** and follow it exactly — component philosophy,
   syntax rules, and its ANTI-TELLS section are mandatory standards for every site:
   - proper components by default (one purpose, thin routes, AntD over native, SCSS modules),
   - no gradient wallpaper, no emoji-icons, no fake stats/testimonials, no ` — `,
     high-contrast ≥16px body text, one signature motion max, real copy, real links.
3. Branch: `git checkout -b rel/<site>` from main locally; on Contabo mirror with a clone/
   checkout at `~/webcannon/<site>` tracking the same branch.
4. Iterate locally → commit → push; on Contabo: pull → install/build/lint/Cypress until green.
5. Text subagents: mirothinker/hy-mt2 or fresh copilot sessions. Images/backgrounds:
   ComfyUI lane with per-type owner approval. Video: same.
6. Commit and push `rel/<site>` to the template repo from Contabo.

## Phase 3 — Land
1. On Contabo: nginx vhost for the domain (follow existing liberland-marketplace vhost
   pattern in /etc/nginx/sites-enabled/), point DNS A record → 207.180.231.104.
2. Send the owner ONE page: buy `<domain>`, set the A record, say done.
3. When confirmed: `certbot --nginx -d <domain>`, reload, verify HTTPS renders. Done.

## Rules
- Multiple sites coexist: one branch, one checkout dir, one nginx vhost, one Node process per site.
- No Vercel, no preview URLs. Cypress component tests pre-deploy ARE the verification — they RUN ONLY on Contabo (yarn cypress:run there), never on this box.
- Public GitHub repos by default unless the owner says private. Private sites: fork/use
  `jindra12/webcannon-template-private` — create it on first private site if missing, keep its
  `main` in sync with the public template's `main`, and cut `rel/<site>` branches there instead.
- Default look: stock Ant Design + the template's escape hatches (SCSS modules, one
  deliberate font pairing) — never the AI-cliché defaults listed in ANTI-TELLS.