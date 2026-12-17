#!/usr/bin/env bash
set -Eeuo pipefail

# ============================================================================
# GitHub Copilot CLI — server-local setup (Oracle of Prague)
# ============================================================================
# Installs @github/copilot into ~/.local (no sudo needed) and configures the
# BYOK provider against this server's loopback inference API, identical to the
# opencode-local workflow. Remote clients use scripts/copilot-client-setup.sh.
# ============================================================================

ORACLE_API="http://127.0.0.1:10110/v1"
COPILOT_PKG="@github/copilot"
COPILOT_VERSION="1.0.125"   # pinned; bump deliberately after review
NPM_PREFIX="$HOME/.local"   # user-level prefix; ~/.local/bin is on PATH

echo "=== GitHub Copilot CLI server-local setup ==="

command -v node &>/dev/null && command -v npm &>/dev/null || {
    echo "ERROR: Node.js/npm required." >&2; exit 1; }

# --- Install pinned package (idempotent) ------------------------------------
CURRENT="$(copilot --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' || true)"
if [[ "$CURRENT" == "$COPILOT_VERSION" ]]; then
    echo "OK: @github/copilot $COPILOT_VERSION already installed."
else
    npm install -g --prefix "$NPM_PREFIX" "$COPILOT_PKG@$COPILOT_VERSION" >&2
    echo "OK: installed $COPILOT_PKG@$COPILOT_VERSION into $NPM_PREFIX"
fi

# --- Write BYOK provider config ----------------------------------------------
CONFIG_DIR="$HOME/.copilot"
PROVIDERS_FILE="$CONFIG_DIR/providers.json"
mkdir -p "$CONFIG_DIR"

if [[ -f "$PROVIDERS_FILE" ]] && ! python3 -c "import json;json.load(open('$PROVIDERS_FILE'))" &>/dev/null; then
    echo "ERROR: existing providers.json is not valid JSON; refusing to overwrite." >&2
    exit 1
fi

cat > "$PROVIDERS_FILE" <<'PROVIDERS_EOF'
{
  "providers": [
    {
      "name": "oracle",
      "type": "openai",
      "baseUrl": "http://127.0.0.1:10110/v1",
      "apiKey": "local"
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
      "capabilities": { "supports": { "toolCalls": true, "streaming": true } }
    },
    {
      "id": "qwen-256k",
      "provider": "oracle",
      "name": "Qwen 256K",
      "wireModel": "qwen4",
      "maxPromptTokens": 253952,
      "maxContextWindowTokens": 262144,
      "maxOutputTokens": 8192,
      "capabilities": { "supports": { "toolCalls": true, "streaming": true } }
    },
    {
      "id": "qwen4-deep",
      "provider": "oracle",
      "name": "Qwen 512K",
      "wireModel": "qwen4",
      "maxPromptTokens": 516096,
      "maxContextWindowTokens": 524288,
      "maxOutputTokens": 8192,
      "capabilities": { "supports": { "toolCalls": true, "streaming": true } }
    },
    {
      "id": "flash-next",
      "provider": "oracle",
      "name": "Qwen Flash Next 256K",
      "maxPromptTokens": 253952,
      "maxContextWindowTokens": 262144,
      "maxOutputTokens": 8192,
      "capabilities": { "supports": { "toolCalls": true, "streaming": true } }
    },
    {
      "id": "inkling",
      "provider": "oracle",
      "name": "Inkling 64K",
      "maxPromptTokens": 57344,
      "maxContextWindowTokens": 65536,
      "maxOutputTokens": 8192,
      "capabilities": { "supports": { "toolCalls": true, "streaming": true } }
    },
    {
      "id": "inkling-256k",
      "provider": "oracle",
      "name": "Inkling 256K",
      "wireModel": "inkling",
      "maxPromptTokens": 253952,
      "maxContextWindowTokens": 262144,
      "maxOutputTokens": 8192,
      "capabilities": { "supports": { "toolCalls": true, "streaming": true } }
    },
    {
      "id": "inkling-deep",
      "provider": "oracle",
      "name": "Inkling 512K",
      "wireModel": "inkling",
      "maxPromptTokens": 516096,
      "maxContextWindowTokens": 524288,
      "maxOutputTokens": 8192,
      "capabilities": { "supports": { "toolCalls": true, "streaming": true } }
    },
    {
      "id": "minicpm5",
      "provider": "oracle",
      "name": "MiniCPM5 CPU 512K",
      "maxPromptTokens": 516096,
      "maxContextWindowTokens": 524288,
      "maxOutputTokens": 8192,
      "capabilities": { "supports": { "toolCalls": true, "streaming": true } }
    },
    {
      "id": "nanbeige",
      "provider": "oracle",
      "name": "Nanbeige CPU 256K",
      "maxPromptTokens": 253952,
      "maxContextWindowTokens": 262144,
      "maxOutputTokens": 8192,
      "capabilities": { "supports": { "toolCalls": true, "streaming": true } }
    },
    {
      "id": "gemma4",
      "provider": "oracle",
      "name": "Gemma4 CPU 256K",
      "maxPromptTokens": 253952,
      "maxContextWindowTokens": 262144,
      "maxOutputTokens": 8192,
      "capabilities": { "supports": { "toolCalls": true, "streaming": true } }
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

echo "OK: wrote $PROVIDERS_FILE (provider 'oracle' -> $ORACLE_API, 16 models)"

# --- Verify server reachability -----------------------------------------------
if curl -sf --max-time 10 "$ORACLE_API/models" &>/dev/null; then
    echo "OK: loopback model API reachable."
else
    echo "ERROR: $ORACLE_API not reachable — is magnitude/llama-swap up?" >&2
    exit 1
fi

copilot config model oracle/chonk
copilot config effortLevel low
echo "=== Done. Usage: copilot   (or: copilot -p 'prompt' --model oracle/qwen4) ==="
