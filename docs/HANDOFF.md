# Oracle handoff — current model identity updated 2026-12-11

The owner ended the broader installation work after a hard reset. The final
scope is local OpenCode on this server with Qwen and Inkling, plus this handoff.
Do not resume other installation, runtime changes or power actions without a
new instruction.

## Start OpenCode on this server

Log in as `jan`, open a terminal, and run:

```bash
cd /home/jan/frankenstein
opencode
```

This is official OpenCode 2.5.1, running on this server and using its files and
terminal. Default: `oracle/qwen4`. In `/model`, choose:

| OpenCode ID | Checkpoint | Client context limit |
|---|---|---|
| `oracle/qwen4` | Tenet Qwen4 Abliterated Unslop v3 Q5_K_M | 64K |
| `oracle/inkling` | Inkling Unbound v3.1 Q4_K_M | 64K |
| `oracle/qwen4-deep` | Same Qwen checkpoint | 512K |
| `oracle/inkling-deep` | Same original Inkling checkpoint | 512K |

Use a separate conversation for deep work. These are client limits over shared
model weights, not proof of four independent fully occupied runtime contexts.

Local CLI configuration: `/home/jan/.config/opencode/opencode.json`.
Local inference: `http://127.0.0.1:10110/v1`. There is no Tailscale/password
setup for this local workflow. Do not pass `--server`; that attaches to another
OpenCode workspace. Existing local CLI sessions remain in its standard home
storage. The earlier optional server service has separate persistent storage
under `.oracle/opencode/`; its imported histories are not automatically merged
into the ordinary CLI home store.

Reusable setup: `./install.sh opencode-local`. It updates only OpenCode's
local configuration, preserving unrelated settings. `opencode reload` reloads
its configuration without restarting the inference router. The local Qwen file-read test passed; the Inkling test did not finish and is
recorded as incomplete. Private logs are `.oracle/opencode-local-*-check.*`.

## Correct model identities — preserve these

- **Qwen:** `mr-andrey-isachenko/Tenet-Qwen4-35B-A3B-Abliterated-Unslop-v3-GGUF`
  at `cdba01bc8e8e32bbb1922e432d81f07ae16fab3c`, Q5_K_M.
  Native ID: `local:hf-snapshot-q5_k_m:5976a23cc767` (the embedded generic
  name belongs to Tenet; never rename GGUF bytes to change a menu label).
  Q8 MTP and F16 vision projector are pinned in `config/qwen4.lock.json`.
  Only this owner-selected Qwen checkpoint may be registered.
- **Inkling:** `nokeepai/Inkling-2-Mini-Unbound-GGUF` at
  `6b0dba38f61bee699689542ec2a9a82750f04341`, v3.1 Q4_K_M, original
  BF16 projector and Magnitude DFlash2 BF16 draft. Native ID:
  `local:inkling-2-mini-unbound-v3.1-q4_k_m:f35bad78852c`.
  The owner explicitly restored this checkpoint and forbade further tuning or
  migration. The abandoned alternate build is removed. See `docs/INKLING.md`.
- Both use **Magnitude 0.3.26 Vulkan** in separate profiles: Qwen on 10100,
  Inkling on 10106. No llama.cpp migration was deployed for either.
- Registry files: `.oracle/registry/{qwen4,inkling}-runtime.json`.
  Live official router config: `.oracle/llama-swap.json`.

## Current limitations and failed checks

Historical Qwen performance measurements below predate the Tenet repair and
must not be presented as measurements of the current checkpoint.

The owner canceled the outstanding debugging work. Its OpenCode session was
interrupted through the native API and the shared request snapshot was empty.
The retired inference path was removed from the current source, model routes,
menus and services. Its dedicated packages, weights, partial downloads and
unfinished build/source files were removed. Conversation histories and Git
history were preserved.

Qwen's observed long delay was a cold prompt: 237,122 uncached input tokens,
about 511 seconds overall, followed by 51.7 tok/s decoding. Subsequent cached
turns decoded at 55–59 tok/s. The restart cleared the live cache. Do not equate
these decoding measurements with time to first answer on a large cold prompt.

Inkling remained in native loading while the shared health endpoint reported
ready. The archived OpenCode verification failed to finish and was interrupted;
its retries were stopped. No new checkpoint, context-size or decoding-setting
change was deployed.

On 2026-12-10 sustained real concurrent responsiveness was validated through
the official router: Inkling and Qwen4 each answered small prompts alone
(34.5 and 53.7 tok/s decode) and simultaneously (32.2 and 33.9 tok/s, no
eviction). Evidence: `benchmarks/2026-12-10-handoff-concurrency-validation.json`.
Four independently fully occupied 64K/512K contexts remain unproven.


## Existing infrastructure and unfinished original scope

The remaining supported processors are GPU and CPU. Existing installed pieces
include ROCm/HIP, Vulkan, Docker/Compose, swap, official llama-swap, Open WebUI,
embeddings, SearXNG, Hermes, OpenCode, native WebUI tools/skills, Playwright and
constrained Git MCP. Earlier evidence is in `benchmarks/`; a running process
alone is not proof of correct end-to-end behavior.


MiroThinker Heretic Q5_K_M, Hy-MT2 Heretic Q5_K_M and voidsip Gemma4 QAT Q4_0
were downloaded and checksum-verified into `.oracle/specialists/`, outside live
Magnitude folders. **They are not runtime-validated or registered.** Other
specialists (PaddleOCR, Molmo3, Unlimited-SVG, TRELLIS.2) were researched
but not installed. Their metadata is under `.oracle/research/specialists/`.

Remaining broad scope includes specialist runtimes, generated multimedia
outputs, ComfyUI dependency resolution, full local RAG/reranking/indexing,
model-management MCP, council scheduling/debate/verification, full context and
speculative-decoding benchmarks, learning/distillation, CAD integrations and
recovery hardware checks. These remain incomplete; do not infer completion
from a downloaded checkpoint or running service.

Media generation in WebUI chat (images/videos) is currently non-functional by
configuration, not defect: native image/video generation features are disabled,
no media backends run as services, and the oracle_models tool's specialist
path cannot execute inside the WebUI container. A full layered diagnosis with
proposed fix options awaits owner approval — see
[media generation](MEDIA-GENERATION.md) and
`benchmarks/2026-12-13-media-generation-diagnosis.json`.

## Memory, access and safeguards

- Current BIOS still reserves 64GiB VRAM; Linux sees about 61GiB. No BIOS,
  GTT/TTM or kernel memory change was applied. Do not apply historical 4GiB UMA
  proposals: the owner later explicitly required preserving the current split.
- Preserve 20% SSD free space (RAM headroom rule retired). Artificial
  aggregate RAM/swap cgroup caps were removed; resource-admission checks remain.
- Web chat: `https://oracle-prague.tail07fa76.ts.net/`.
- Private model API: `https://oracle-prague.tail07fa76.ts.net:8444/v1`.
- Optional separate server-side OpenCode workspace: Tailnet port 8443.
- Secrets, model weights, caches and private histories remain ignored under
  `.oracle/`. Never commit them. Do not expose inference publicly or change SSH
  or the T-Mobile router.
- Earlier work in progress is preserved in Git as an **unfinished snapshot**;
  those scripts are not all validated installation milestones. Do not run
  `install.sh all` as a recovery action. Inspect individual modules first.
