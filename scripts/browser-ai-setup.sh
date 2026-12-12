#!/usr/bin/env bash
set -Eeuo pipefail

# ============================================================================
# Browser AI Setup — Oracle of Prague Workstation (Linux + Chrome)
# ============================================================================
# Sets up browser-based AI on your computer, local-first:
#
#   1. Copilot CLI with Oracle models (BYOK via your private tailnet)
#   2. Playwright MCP — lets AI assistants drive your REAL Chrome browser
#      through the official Playwright Extension (your logged-in sessions,
#      with your approval and tab-ownership controls)
#   3. Guided setup for Page Assist — right-click/sidebar AI actions on any
#      webpage, powered by your own Oracle models
#
# Run on any Linux computer connected to the Oracle tailnet:
#
#   curl -fsSL https://oracle-prague.tail07fa76.ts.net/static/browser-ai-setup.sh | bash
#
# Everything runs locally on this machine; only model inference goes to the
# Oracle server over your private Tailscale network. No ports are exposed.
# ============================================================================

ORACLE_API="https://oracle-prague.tail07fa76.ts.net:8444/v1"
ORACLE_HOST="oracle-prague.tail07fa76.ts.net"
COPILOT_SETUP_URL="https://oracle-prague.tail07fa76.ts.net/static/copilot-client-setup.sh"

echo "=== Browser AI Setup for Oracle of Prague ==="
echo

# ---------------------------------------------------------------------------
# [1/5] Prerequisites
# ---------------------------------------------------------------------------
echo "[1/5] Checking prerequisites..."

if ! command -v node &>/dev/null; then
    echo "ERROR: Node.js is not installed." >&2
    echo "Install Node.js 20 or newer (22+ recommended):" >&2
    echo "  - Ubuntu/Debian: curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash - && sudo apt install -y nodejs" >&2
    echo "  - Or via nvm:    https://github.com/nvm-sh/nvm" >&2
    exit 1
fi

if ! command -v npm &>/dev/null; then
    echo "ERROR: npm is not installed." >&2
    exit 1
fi

NODE_MAJOR=$(node --version | sed 's/^v//' | cut -d. -f1)
if [[ "$NODE_MAJOR" -lt 20 ]]; then
    echo "ERROR: Node.js 20 or newer is required (found $(node --version))." >&2
    exit 1
fi

echo "  OK: Node.js $(node --version), npm $(npm --version)"

# Check tailnet connectivity to the Oracle server
if ! getent hosts "$ORACLE_HOST" &>/dev/null; then
    echo "  WARNING: Cannot resolve $ORACLE_HOST." >&2
    echo "  Make sure Tailscale is installed and connected to the Oracle tailnet:" >&2
    echo "    https://tailscale.com/download" >&2
    echo "  Setup will continue, but nothing will work until the tailnet is reachable." >&2
fi

# ---------------------------------------------------------------------------
# [2/5] Copilot CLI with Oracle models (BYOK)
# ---------------------------------------------------------------------------
echo
echo "[2/5] GitHub Copilot CLI + Oracle models..."

COPILOT_READY=true
if ! command -v copilot &>/dev/null; then
    COPILOT_READY=false
fi
if [[ ! -f "$HOME/.copilot/providers.json" ]] || ! grep -q '"oracle"' "$HOME/.copilot/providers.json" 2>/dev/null; then
    COPILOT_READY=false
fi

if [[ "$COPILOT_READY" == "true" ]]; then
    echo "  OK: Copilot CLI with Oracle provider is already configured"
else
    echo "  Copilot CLI / Oracle BYOK setup not found — running the standard setup..."
    if ! curl -fsSL "$COPILOT_SETUP_URL" | bash; then
        echo "ERROR: Copilot CLI setup failed. You can retry later with:" >&2
        echo "  curl -fsSL $COPILOT_SETUP_URL | bash" >&2
        exit 1
    fi
fi

# ---------------------------------------------------------------------------
# [3/5] Browser automation via Playwright MCP (local-first)
# ---------------------------------------------------------------------------
echo
echo "[3/5] Configuring Playwright browser automation (MCP)..."

# Verify the Playwright MCP package is available and runnable
if ! npx -y @playwright/mcp@latest --version &>/dev/null; then
    echo "ERROR: Could not run @playwright/mcp via npx." >&2
    echo "Check your network/npm registry access and try again." >&2
    exit 1
fi
PW_VERSION=$(npx -y @playwright/mcp@latest --version 2>/dev/null | tail -1)
echo "  OK: Playwright MCP available (version $PW_VERSION)"

# Configure the browser MCP server in Copilot CLI's user configuration.
# Uses node for safe JSON merging with a timestamped backup of any existing config.
COPILOT_CONFIG_DIR="$HOME/.copilot"
MCP_CONFIG_FILE="$COPILOT_CONFIG_DIR/mcp-config.json"

mkdir -p "$COPILOT_CONFIG_DIR"

node -e '
const fs = require("fs");
const path = require("path");
const configFile = process.argv[1];

let config = {};
if (fs.existsSync(configFile)) {
    const backup = configFile + ".backup." + new Date().toISOString().replace(/[:.]/g, "-");
    fs.copyFileSync(configFile, backup);
    console.log("  Existing configuration backed up to: " + backup);
    try {
        config = JSON.parse(fs.readFileSync(configFile, "utf8"));
    } catch (e) {
        console.error("ERROR: Existing mcp-config.json could not be parsed: " + e.message);
        process.exit(1);
    }
}

config.mcpServers = config.mcpServers || {};
config.mcpServers["browser"] = {
    command: "npx",
    args: ["-y", "@playwright/mcp@latest", "--extension"],
    tools: ["*"]
};

fs.writeFileSync(configFile, JSON.stringify(config, null, 2) + "\n");
console.log("  Browser automation MCP server configured for Copilot CLI.");
' "$MCP_CONFIG_FILE"

echo "  OK: MCP configuration written to $MCP_CONFIG_FILE"

# ---------------------------------------------------------------------------
# [4/5] Verification
# ---------------------------------------------------------------------------
echo
echo "[4/5] Verifying setup..."

VERIFY_OK=true

# Validate the MCP config file is well-formed JSON
if node -e 'JSON.parse(require("fs").readFileSync(process.argv[1], "utf8"))' "$MCP_CONFIG_FILE" 2>/dev/null; then
    echo "  OK: Copilot MCP configuration is valid"
else
    echo "  ERROR: MCP configuration file is not valid JSON" >&2
    VERIFY_OK=false
fi

# Check Copilot CLI availability
if command -v copilot &>/dev/null; then
    echo "  OK: Copilot CLI installed ($(copilot --version 2>/dev/null | head -1 || echo 'version unknown'))"
else
    echo "  ERROR: Copilot CLI not available" >&2
    VERIFY_OK=false
fi

# Test Oracle API connectivity (lightweight models endpoint check)
if curl -sf --max-time 10 "$ORACLE_API/models" &>/dev/null; then
    echo "  OK: Connected to Oracle model API at $ORACLE_API"
else
    echo "  WARNING: Cannot reach Oracle API right now." >&2
    echo "  Ensure Tailscale is connected — everything will work once reachable." >&2
fi

if [[ "$VERIFY_OK" != "true" ]]; then
    echo
    echo "Some verification checks failed. Review the messages above." >&2
    exit 1
fi

# ---------------------------------------------------------------------------
# [5/5] Manual browser steps (guided)
# ---------------------------------------------------------------------------
echo
echo "[5/5] Final step: browser extensions (requires your interaction)"
echo
echo "  Three free, maintained Chrome extensions complete the setup."
echo "  Install them from the Chrome Web Store:"
echo
echo "  1. Page Assist — right-click & sidebar AI assistant"
echo "     https://chromewebstore.google.com/detail/page-assist/jfgfiigpkhlkbnfnbobbkinehhfdhndo"
echo
echo "     After installing, connect it to your own models:"
echo "       - Click the Page Assist icon -> Settings (gear)"
echo "       - Go to 'OpenAI Compatible API' -> 'Add Provider'"
echo "       - Choose 'Custom' and enter:"
echo "           Provider Name: Oracle Prague"
echo "           Base URL:      $ORACLE_API"
echo "           API Key:       tailscale"
echo "       - Save, then select the models you want from the fetched list"
echo "         (e.g. qwen4, flash-next for everyday use)."
echo "       - You can now chat with any webpage and use right-click AI actions:"
echo "         select text -> right-click -> Summarize / Translate / Explain,"
echo "         or open the sidebar with Ctrl+Shift+Y."
echo
echo "  2. Playwright Extension — lets AI assistants work in your real browser"
echo "     https://chromewebstore.google.com/detail/playwright-extension/mmlmfjhmonkocbjadbfplnigmagldckm"
echo
echo "     This bridges Copilot CLI (and other MCP clients) to your actual Chrome"
echo "     tabs, reusing your logged-in sessions. You stay in control:"
echo "       - The first time an AI uses browser tools, Chrome asks you to approve"
echo "         the connection and choose which tabs it may own."
echo "       - An AI can only act on tabs you approved plus any it opened itself."
echo "       - Click the extension icon anytime to see connected clients, revoke"
echo "         access, or rotate the authentication token."
echo
echo "  3. GitHub Copilot Extension — optional first-party browser integration"
echo "     https://chromewebstore.google.com/detail/github-copilot/hblomdgalaelcilcdepgohfcogjiijhe"
echo
echo "     With this extension you can also enable Copilot CLI's built-in"
echo "     'browser-use' plugin: start 'copilot', type /plugin, find and enable"
echo "     'browser-use', then start a new session. It offers native browser"
echo "     tasks alongside the Playwright MCP tools configured by this script."
echo
echo "=== Setup complete ==="
echo
echo "What you now have:"
echo "  - Copilot CLI powered by your Oracle models (BYOK over tailnet)"
echo "  - Browser automation: AI can navigate, read and act in your real Chrome"
echo "    tabs through the Playwright Extension bridge (with your approval)"
echo "  - Page Assist: right-click & sidebar AI actions on any webpage"
echo
echo "Try it:"
echo "  copilot"
echo "  > Open my browser and check the news on a site I'm logged into"
echo
echo "Security notes:"
echo "  - Browser automation attaches to YOUR browser with YOUR sessions;"
echo "    only grant access to tabs you are comfortable sharing."
echo "  - Everything stays local + your private tailnet; no ports are exposed."
echo "  - Manage or revoke AI access anytime via the Playwright Extension icon."