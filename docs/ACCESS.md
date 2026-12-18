# Local OpenCode with Oracle inference

OpenCode runs on **the computer where you launch it**. Files, terminal commands,
Git and tests stay on that computer. Oracle supplies model inference over your
private Tailscale network.

## On the Oracle server itself

Open a terminal as `jan` and run:

```bash
cd /home/jan/frankenstein
opencode
```

This runs OpenCode on this server with local file/terminal tools. The default
model is **Qwen 64K (Tenet v3 Q5_K_M)**. Use `/model` to select **Inkling Unbound v3.1**,
or the corresponding **512K** choice. The provider uses
`http://127.0.0.1:10110/v1`; no Tailscale login or password setup is required
on this server. Do not use `--server` for this local workflow.

To restore this local CLI configuration later:
`./install.sh opencode-local`. See [HANDOFF.md](HANDOFF.md) for the frozen
checkpoint identities and remaining issues.

## If Tailscale and OpenCode are already installed

Connect Tailscale to the same Google account as Oracle, then run this **once on
your client computer**:

```bash
opencode auth login https://oracle-prague.tail07fa76.ts.net
```

This is OpenCode's built-in provider discovery/login. It checks the connected
Tailscale device and remembers Oracle's model configuration in OpenCode's own
local store. No downloaded setup script, copied password, environment-variable
setup, JSON editing or SSH tunnel is required.

Afterward, open a terminal in your local repository and run:

```bash
opencode
```

Use `/models` to select Oracle's models. Do not use `--server` for this workflow:
that option attaches to an OpenCode server running elsewhere.

## Fresh Ubuntu PC

Download the official [Tailscale 1.106.4 Ubuntu amd64 package](https://pkgs.tailscale.com/stable/ubuntu/pool/tailscale_1.106.4_amd64.deb)
into your Downloads directory. For an ARM64 computer, use the
[official package list](https://pkgs.tailscale.com/stable/) to select ARM64.
Open a terminal in the directory containing the downloaded package.

Install the normal packages and sign into Tailscale:

```bash
sudo apt install -y ./tailscale_1.106.4_amd64.deb nodejs npm && sudo tailscale up
```

Open the login URL it prints and use the same Google account as Oracle. Then
install official OpenCode and connect its local client to Oracle's provider:

```bash
sudo npm install -g @opencode/cli@2.5.1 && opencode auth login https://oracle-prague.tail07fa76.ts.net
```

Once connected, use plain `opencode` from your local repository. No installer
script or manual credential configuration is involved.

## GitHub Copilot CLI

GitHub Copilot CLI can also use Oracle's models through its bring-your-own-key
(BYOK) support for OpenAI-compatible endpoints. Note that the correct npm
package is **`@github/copilot`** (not `@github/copilot-cli`).

On any computer connected to the Oracle tailnet with Node.js and npm
installed, run this single command:

```bash
curl -fsSL https://oracle-prague.tail07fa76.ts.net/static/copilot-client-setup.sh | bash
```

The script will:

1. Check that Node.js and npm are available.
2. Verify the `@github/copilot` package exists in the npm registry, then
   install it globally.
3. Configure `~/.copilot/providers.json` with the Oracle provider pointing at
   `https://oracle-prague.tail07fa76.ts.net:8444/v1`, including 19 configured
   profiles (Chonk 64K/256K/512K, Qwen, Inkling, Flash Next and the CPU
   specialists) with their context limits.
4. Test connectivity to the Oracle model API.

After installation, start using Oracle models with:

```bash
copilot --model oracle/qwen4        # or any configured model
copilot                          # interactive session; use /model to switch
```

Tailscale is the authentication boundary — no separate API key or GitHub sign-in
is needed for model access itself (the placeholder `tailscale` is used in the
API-key field). Some Copilot CLI features may still ask for GitHub
authentication; that is optional for BYOK model usage.

The setup script lives in this repository at
`scripts/copilot-client-setup.sh` and is published through the same private
web endpoint as the rest of the client configuration. For a fresh machine, see
the [Fresh Ubuntu PC](#fresh-ubuntu-pc) section for Tailscale and Node.js
installation first.

## Browser AI on your computer (Linux + Chrome)

For a browser-based AI experience on your own machines — right-click actions,
chatting with pages, and AI assistants that work in your real browser — run
this single command on any Linux computer connected to the tailnet:

```bash
curl -fsSL https://oracle-prague.tail07fa76.ts.net/static/browser-ai-setup.sh | bash
```

The script sets up a **local-first** workstation configuration (everything
runs on your computer; only model inference goes to Oracle over the private
tailnet — no exposed ports):

1. **Copilot CLI with Oracle models** — installs and configures BYOK access
   to all Oracle models (see the GitHub Copilot CLI section above).
2. **Playwright MCP browser automation** — configures `~/.copilot/mcp-config.json`
   so AI assistants can drive your *real* Chrome browser through the official
   Microsoft **Playwright Extension**. This reuses your logged-in sessions
   (Twitter, etc.) with strict safety controls: you approve each connection,
   choose which tabs an AI may own, and can revoke access anytime.
3. **Page Assist guidance** — step-by-step instructions to connect the
   open-source Page Assist extension to Oracle's OpenAI-compatible API for
   sidebar chat and right-click AI actions (summarize, translate, explain)
   on any webpage, powered by your own models.

The setup uses only maintained tools: official Playwright MCP (Microsoft),
Page Assist (open source, 380K+ users) and GitHub Copilot CLI. After the
script runs, three free Chrome Web Store extensions complete the experience —
the script prints direct links and exact configuration values for each.

Quick usage once set up:

```bash
copilot
# > Open my browser and check what I missed on Twitter today
```

Security: browser automation attaches to your real browser with your sessions.
Only grant access to tabs you are comfortable sharing; the Playwright
Extension's client-management page shows and revokes all AI connections.

## Chat and API

- Web chat: **https://oracle-prague.tail07fa76.ts.net/**. Use your existing WebUI
  account; enable Web Search in the chat controls for online lookup.
- Model API: **https://oracle-prague.tail07fa76.ts.net:8444/v1**.
- Docs RAG (MCP): **https://oracle-prague.tail07fa76.ts.net:8445/mcp** — Streamable
  HTTP MCP server exposing `oracle_rag_search` over the Qdrant `oracle-docs`
  knowledge base (`scripts/oracle-rag-mcp.py`, systemd user unit
  `oracle-rag-mcp.service`). On any tailnet machine, register it with:
  `copilot mcp add --transport http oracle-rag https://oracle-prague.tail07fa76.ts.net:8445/mcp`
  (the client setup script does this automatically). On this box itself a local
  stdio registration of the same script also works.

The API uses the owner-only tailnet as its authentication boundary. No second
API password is required. If another client requires a nonempty API-key field,
use `tailscale` as a placeholder. The underlying listener stays on loopback;
Tailscale Funnel is disabled, so inference is not public.

## Mobile apps (Android and iPhone)

Install the Tailscale app first, then one of these real client apps — not a
browser tab:

- **Conduit** (recommended; GPL-3.0, both stores): native Open WebUI mode with
  chats, agents and tools, plus direct OpenAI-compatible/Hermes modes. Point it
  at `https://oracle-prague.tail07fa76.ts.net/` or the 8444 API.
- **Airgap** (both stores): any OpenAI-compatible server; keys in Keychain/
  Keystore, no relay.
- **LocalMind** (both stores, MIT): open-source client with MCP support.

Android alternatives: LlmDev (Open WebUI mode, Wake-on-LAN). All keep chats on
the phone and talk straight to the server over the tailnet. If the server is
off, Wake-on-LAN or the Tapo P110 socket recovers it.

## GPU context choices

In OpenCode's `/model` menu, use `oracle/qwen4` or `oracle/inkling` for the
ordinary 64K client limits. The deep choices are `oracle/qwen4-deep` and
`oracle/inkling-deep`, each configured for 512K (524,288 tokens). The owner
reduced the previous 1M targets. Use a separate conversation for deep work;
these aliases share the existing GPU model weights. Full filled-window
throughput and the additional simultaneous 64K caches remain unvalidated.
If the deep choices are missing from an older client snapshot, repeat the
native provider login command above to obtain the updated model configuration.

## Codex histories

Five local Codex histories have been migrated and verified on Oracle. To copy
those official exports into your local OpenCode store, see
[CODEX-MIGRATION.md](CODEX-MIGRATION.md).

## Startup and verification

Tailscale and Oracle services are configured for automatic startup; models load
on demand, with Inkling and Qwen4 now requested at router startup. A physical
cold-boot test remains unperformed.

Native provider discovery was verified over private HTTPS. The native login was
tested in a clean local OpenCode profile using the real Tailscale device lookup.
An isolated local file-tool test verified that repository access stays local and
only inference goes to Oracle. A separate fresh-computer package install still
requires running the standard package commands on that computer.

If the hostname does not resolve, check `tailscale status` and the selected
Google account. OpenCode must run locally; do not attach it to the server's
OpenCode service when you want to work on local files.
