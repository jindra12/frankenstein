#!/usr/bin/env bash
set -Eeuo pipefail

# ============================================================================
# GitHub Copilot CLI Setup for Oracle of Prague
# ============================================================================
# Installs GitHub Copilot CLI and connects it to the oracle-prague model
# server over your private Tailscale network (BYOK configuration).
#
# Run on any computer that is connected to the oracle tailnet:
#
#   curl -fsSL https://oracle-prague.tail07fa76.ts.net/static/copilot-client-setup.sh | bash
#
# Prerequisites: Node.js and npm must be installed (https://nodejs.org).
# ============================================================================

ORACLE_API="https://oracle-prague.tail07fa76.ts.net:8444/v1"
COPILOT_PKG="@github/copilot"

echo "=== GitHub Copilot CLI Setup for Oracle of Prague ==="
echo

# ---------------------------------------------------------------------------
# 1. Check prerequisites
# ---------------------------------------------------------------------------
echo "[1/4] Checking prerequisites..."

if ! command -v node &>/dev/null; then
    echo "ERROR: Node.js is not installed." >&2
    echo "Install Node.js (with npm) first:" >&2
    echo "  - Ubuntu/Debian: sudo apt install nodejs npm" >&2
    echo "  - Fedora/RHEL:   sudo dnf install nodejs npm" >&2
    echo "  - macOS:         brew install node" >&2
    echo "  - Windows:       download from https://nodejs.org/" >&2
    exit 1
fi

if ! command -v npm &>/dev/null; then
    echo "ERROR: npm is not installed. It usually ships with Node.js." >&2
    exit 1
fi

echo "  OK: Node.js $(node --version), npm $(npm --version)"

# ---------------------------------------------------------------------------
# 2. Install GitHub Copilot CLI (verify package exists before installing)
# ---------------------------------------------------------------------------
echo
echo "[2/4] GitHub Copilot CLI..."

# Verify the package actually exists in the npm registry before installing.
if ! npm view "$COPILOT_PKG" version &>/dev/null; then
    echo "ERROR: Package '$COPILOT_PKG' was not found in the npm registry." >&2
    echo "The package name may have changed. Check https://www.npmjs.com/package/$COPILOT_PKG" >&2
    exit 1
fi

# Always reinstall, including when an existing copilot command is present.
if ! npm install -g --force "$COPILOT_PKG"; then
    echo "ERROR: Failed to install $COPILOT_PKG." >&2
    echo "If you see a permissions error, try: sudo npm install -g $COPILOT_PKG" >&2
    exit 1
fi

# npm 9+ removed 'npm bin -g'; derive the global bin dir from the prefix.
NPM_GLOBAL_BIN="$(npm prefix -g)/bin"
if [[ ":$PATH:" != *":$NPM_GLOBAL_BIN:"* ]]; then
    export PATH="$NPM_GLOBAL_BIN:$PATH"
    echo "  NOTE: Added $NPM_GLOBAL_BIN to PATH for this session."
    echo "        To make it permanent, add this to your shell profile (~/.bashrc or ~/.zshrc):"
    echo "          export PATH=\"$NPM_GLOBAL_BIN:\$PATH\""
fi
if ! command -v copilot &>/dev/null; then
    echo "ERROR: 'copilot' command not found after installation." >&2
    echo "Check that your npm global directory is in your PATH." >&2
    echo "Run 'npm prefix -g' to find it, then add its 'bin' subdirectory to your PATH." >&2
    exit 1
fi

echo "  OK: installed/reinstalled ($(copilot --version 2>/dev/null | head -1 || echo 'version unknown'))"

# ---------------------------------------------------------------------------
# 3. Configure BYOK provider pointing at the oracle-prague server
# ---------------------------------------------------------------------------
echo
echo "[3/4] Configuring Oracle model provider..."

CONFIG_DIR="$HOME/.copilot"
PROVIDERS_FILE="$CONFIG_DIR/providers.json"

mkdir -p "$CONFIG_DIR"

# Back up any existing providers.json before overwriting
if [[ -f "$PROVIDERS_FILE" ]]; then
    BACKUP="$PROVIDERS_FILE.backup.$(date +%Y%m%d%H%M%S)"
    cp "$PROVIDERS_FILE" "$BACKUP"
    echo "  Existing configuration backed up to: $BACKUP"
fi

cat > "$PROVIDERS_FILE" <<'PROVIDERS_EOF'
{
  "providers": [
    {
      "name": "oracle",
      "type": "openai",
      "baseUrl": "https://oracle-prague.tail07fa76.ts.net:8444/v1",
      "apiKey": "tailscale"
    }
  ],
  "models": [
    {"id": "chonk", "provider": "oracle", "name": "Nemo Chonk 64K", "wireModel": "chonk", "maxPromptTokens": 57344, "maxContextWindowTokens": 65536, "maxOutputTokens": 8192, "capabilities": {"supports": {"toolCalls": true, "streaming": true, "reasoning_effort": ["low", "high", "max"]}}},
    {"id": "chonk-256k", "provider": "oracle", "name": "Nemo Chonk 256K", "wireModel": "chonk", "maxPromptTokens": 253952, "maxContextWindowTokens": 262144, "maxOutputTokens": 8192, "capabilities": {"supports": {"toolCalls": true, "streaming": true, "reasoning_effort": ["low", "high", "max"]}}},
    {"id": "chonk-deep", "provider": "oracle", "name": "Nemo Chonk 512K", "wireModel": "chonk", "maxPromptTokens": 516096, "maxContextWindowTokens": 524288, "maxOutputTokens": 8192, "capabilities": {"supports": {"toolCalls": true, "streaming": true, "reasoning_effort": ["low", "high", "max"]}}},
    {
      "id": "qwen4",
      "provider": "oracle",
      "name": "Qwen 64K",
      "maxPromptTokens": 57344,
      "maxContextWindowTokens": 65536,
      "maxOutputTokens": 8192,
      "capabilities": {
        "supports": {
          "toolCalls": true,
          "streaming": true,
          "reasoning_effort": ["low", "high", "max"]
        }
      }
    },
    {
      "id": "qwen-256k",
      "provider": "oracle",
      "name": "Qwen 256K",
      "wireModel": "qwen4",
      "maxPromptTokens": 253952,
      "maxContextWindowTokens": 262144,
      "maxOutputTokens": 8192,
      "capabilities": {
        "supports": {
          "toolCalls": true,
          "streaming": true,
          "reasoning_effort": ["low", "high", "max"]
        }
      }
    },
    {
      "id": "qwen4-deep",
      "provider": "oracle",
      "name": "Qwen 512K",
      "wireModel": "qwen4",
      "maxPromptTokens": 516096,
      "maxContextWindowTokens": 524288,
      "maxOutputTokens": 8192,
      "capabilities": {
        "supports": {
          "toolCalls": true,
          "streaming": true,
          "reasoning_effort": ["low", "high", "max"]
        }
      }
    },
    {
      "id": "flash-next",
      "provider": "oracle",
      "name": "Qwen Flash Next 256K",
      "maxPromptTokens": 253952,
      "maxContextWindowTokens": 262144,
      "maxOutputTokens": 8192,
      "capabilities": {
        "supports": {
          "toolCalls": true,
          "streaming": true
        }
      }
    },
    {
      "id": "inkling",
      "provider": "oracle",
      "name": "Inkling 64K",
      "maxPromptTokens": 57344,
      "maxContextWindowTokens": 65536,
      "maxOutputTokens": 8192,
      "capabilities": {
        "supports": {
          "toolCalls": true,
          "streaming": true
        }
      }
    },
    {
      "id": "inkling-256k",
      "provider": "oracle",
      "name": "Inkling 256K",
      "wireModel": "inkling",
      "maxPromptTokens": 253952,
      "maxContextWindowTokens": 262144,
      "maxOutputTokens": 8192,
      "capabilities": {
        "supports": {
          "toolCalls": true,
          "streaming": true
        }
      }
    },
    {
      "id": "inkling-deep",
      "provider": "oracle",
      "name": "Inkling 512K",
      "wireModel": "inkling",
      "maxPromptTokens": 516096,
      "maxContextWindowTokens": 524288,
      "maxOutputTokens": 8192,
      "capabilities": {
        "supports": {
          "toolCalls": true,
          "streaming": true
        }
      }
    },
    {
      "id": "minicpm5",
      "provider": "oracle",
      "name": "MiniCPM5 CPU 512K",
      "maxPromptTokens": 516096,
      "maxContextWindowTokens": 524288,
      "maxOutputTokens": 8192,
      "capabilities": {
        "supports": {
          "toolCalls": true,
          "streaming": true
        }
      }
    },
    {
      "id": "nanbeige",
      "provider": "oracle",
      "name": "Nanbeige CPU 256K",
      "maxPromptTokens": 253952,
      "maxContextWindowTokens": 262144,
      "maxOutputTokens": 8192,
      "capabilities": {
        "supports": {
          "toolCalls": true,
          "streaming": true
        }
      }
    },
    {
      "id": "gemma4",
      "provider": "oracle",
      "name": "Gemma4 CPU 256K",
      "maxPromptTokens": 253952,
      "maxContextWindowTokens": 262144,
      "maxOutputTokens": 8192,
      "capabilities": {
        "supports": {
          "toolCalls": true,
          "streaming": true
        }
      }
    },
    {
      "id": "hy-mt2",
      "provider": "oracle",
      "name": "Hy-MT2 CPU 256K",
      "maxPromptTokens": 253952,
      "maxContextWindowTokens": 262144,
      "maxOutputTokens": 8192
    },
    {
      "id": "mirothinker",
      "provider": "oracle",
      "name": "MiroThinker CPU 256K",
      "maxPromptTokens": 253952,
      "maxContextWindowTokens": 262144,
      "maxOutputTokens": 8192
    },
    {
      "id": "molmo3",
      "provider": "oracle",
      "name": "Molmo3 CPU 256K",
      "maxPromptTokens": 253952,
      "maxContextWindowTokens": 262144,
      "maxOutputTokens": 8192
    },
    {
      "id": "paddleocr",
      "provider": "oracle",
      "name": "PaddleOCR-VL CPU 256K",
      "maxPromptTokens": 253952,
      "maxContextWindowTokens": 262144,
      "maxOutputTokens": 8192
    },
    {
      "id": "unlimited-svg",
      "provider": "oracle",
      "name": "Unlimited-SVG CPU 256K",
      "maxPromptTokens": 253952,
      "maxContextWindowTokens": 262144,
      "maxOutputTokens": 8192
    },
    {
      "id": "minicpm-v",
      "provider": "oracle",
      "name": "MiniCPM-V CPU 256K",
      "maxPromptTokens": 253952,
      "maxContextWindowTokens": 262144,
      "maxOutputTokens": 8192
    }
  ]
}
PROVIDERS_EOF

echo "  OK: configuration written to $PROVIDERS_FILE"
echo "  Provider: oracle ($ORACLE_API)"
echo "  Models:   19 configured (Chonk, Qwen, Inkling, Flash Next, and CPU specialists)"

# ---------------------------------------------------------------------------
# 3b. Register the Oracle Docs RAG MCP server (remote over tailnet)
# ---------------------------------------------------------------------------
if command -v copilot &>/dev/null; then
    if copilot mcp list 2>/dev/null | grep -q '^oracle-rag'; then
        echo "  OK: oracle-rag MCP already registered"
    else
        RAG_URL=$(echo "$ORACLE_API" | sed 's|:8444/v1$|:8445|')/mcp
        copilot mcp add --transport http oracle-rag "$RAG_URL" \
            && echo "  OK: oracle-rag MCP registered (grounded retrieval for every session)" \
            || echo "  WARNING: could not register oracle-rag MCP; re-run 'copilot mcp add --transport http oracle-rag $RAG_URL'" >&2
    fi
    mkdir -p "$HOME/.copilot/instructions"
    BASE_URL=$(echo "$ORACLE_API" | sed 's|:8444/v1$||')
    for f in oracle-rag.instructions.md deep-research.instructions.md; do
        [ -f "$HOME/.copilot/instructions/$f" ] || \
            curl -fsSL "${BASE_URL}/static/$f" -o "$HOME/.copilot/instructions/$f" \
                && echo "  OK: installed $f" || echo "  WARNING: could not fetch $f" >&2
    done
    mkdir -p "$HOME/.copilot/skills/deep-research"
    if [ ! -f "$HOME/.copilot/skills/deep-research/SKILL.md" ]; then
        curl -fsSL "${BASE_URL}/static/deep-research-SKILL.md" \
            -o "$HOME/.copilot/skills/deep-research/SKILL.md" \
            && echo "  OK: deep-research skill installed" \
            || echo "  WARNING: could not fetch deep-research skill" >&2
    fi
fi

# ---------------------------------------------------------------------------
# 4. Verify connectivity to the oracle server
# ---------------------------------------------------------------------------
echo
echo "[4/4] Testing connection to Oracle server..."

if curl -sf --max-time 10 "$ORACLE_API/models" &>/dev/null; then
    echo "  OK: connected to $ORACLE_API"

    if command -v python3 &>/dev/null; then
        echo
        echo "  Models available on the server:"
        curl -s "$ORACLE_API/models" | python3 -c "
import json, sys
try:
    data = json.load(sys.stdin)
    for m in data.get('data', []):
        print(f\"    - {m['id']}\")
except Exception:
    pass
" 2>/dev/null || echo "    (could not parse model list)"
    fi
else
    echo "  WARNING: Could not reach $ORACLE_API" >&2
    echo "  Make sure Tailscale is installed, connected to the oracle tailnet," >&2
    echo "  and that this machine can reach oracle-prague.tail07fa76.ts.net." >&2
    echo "  Your configuration has been saved and will work once connected." >&2
fi

# ---------------------------------------------------------------------------
# Done
# ---------------------------------------------------------------------------
echo
echo "=== Setup complete ==="
echo
echo "GitHub Copilot CLI is now configured to use Oracle of Prague models."
echo
echo "Get started:"
copilot config model oracle/chonk
copilot config effortLevel low
echo "  copilot                          # interactive session (default model)"
echo "  copilot --model oracle/qwen4    # start with a specific model"
echo
echo "Inside a session, type /model to browse and switch models."
echo "Configuration file: $PROVIDERS_FILE"
echo
echo "Note: GitHub authentication may still be required for some Copilot"
echo "features. Run 'copilot' and follow the sign-in prompt if asked."
