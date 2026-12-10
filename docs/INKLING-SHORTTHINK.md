> Archived configuration: retired at the owner’s request on 2026-12-10.
> The active checkpoint is documented in [INKLING.md](INKLING.md).
> Do not redeploy this ShortThink configuration.

# Inkling ShortThink V2.1

Active source: [Private-AI-US Inkling ShortThink V2 CodingAgent GGUF](https://huggingface.co/Private-AI-US/Inkling-2-Mini-Abliterated-ShortThink-V2-CodingAgent-GGUF),
immutable revision `64baee0c37207bcf3ba4ce9b5eb870115f9dd9ae`, Apache-2.0.
Exact sizes and SHA-256 values are in [the active lock](../config/inkling.lock.json).

The requested `Inkling-2-Mini-Abliterated-ShortThink-V2.1-CodingAgent-GSQ-RCO-IQ3_S.gguf`
is 11,425,259,648 bytes. The included DSpark Q8 draft is 404,128,576 bytes and
the BF16 projector is 641,806,176 bytes. All three passed full checksum
verification. Magnitude labels this mixed-quantization target `IQ4_NL`; selection
uses the verified file and its recognized `inkling2_loop` architecture rather
than that inconsistent display label. No weights were modified or substituted.

The active runtime remains Magnitude 0.3.23 Vulkan on the Radeon 8060S, in its
existing isolated profile on port 10106. Native model ID:
`local:inkling-2-mini-gsq-rco-iq3_s:da19642ea6e2`.
API aliases, 64K standard and 512K deep capacities, memory admission, the other
models and private access remain unchanged. The router uses the protected groups
documented in [ROUTER-RESIDENCY.md](ROUTER-RESIDENCY.md).

The existing official Magnitude BF16 DFlash2 draft remains selected. Real
inference produced proposed and accepted draft tokens; this is not just a
configuration flag. Automatic tool calls and the actual tool-result round trip,
strict JSON with an explicit JSON instruction, streaming, and BF16-projector
vision all passed. [Functional evidence](../benchmarks/2026-12-10-inkling-shortthink-v2-1-functional.json).

The first request included about 464 seconds of cold preparation/loading.
Once warm, the six checks took approximately 0.99, 7.95, 2.28, 5.34, 1.49 and
13.09 seconds respectively. These different short tasks are not a controlled
before/after throughput benchmark, and the publisher's P100 numbers have not
been reproduced on this Radeon.

Two limits remain explicit:

- Magnitude rejects the included DSpark draft: `mask_embd.weight` expects
  `[2304]` but the file contains `[7, 2304]`. The original verified DSpark file
  is retained. It has not been reshaped or falsely marked supported. A compatible
  llama.cpp Vulkan DSpark path remains to be validated; it is not the active
  default. Magnitude itself uses its native tool-template/parser path; if a
  llama-server path is deployed, its launcher must explicitly include `--jinja`.
- The ambiguous instruction “return it in the answer field” exhausted a
  256-token limit in the reasoning channel, even with native effort `none`.
  Explicitly requesting a JSON object passed the same strict schema. Do not
  treat this as comprehensive structured-output conformance. The failed
  synthetic reports remain private under `.oracle/benchmarks/`.

Reuse: `./install.sh inkling-artifacts`, `./install.sh inkling-register`, then
`./install.sh inkling-validate`. Registration preserves unrelated registry fields
and saves the old checkpoint registration privately before switching IDs.
Activation needs the generated router config applied through an idle-window
migration; validation alone does not change the router mapping.

Rollback: the previous files remain in `.oracle/models/inkling-v3-1` and its
original manifest remains `config/inkling-v3.1.lock.json`. Restore the saved
runtime registry from `.oracle/backups/inkling-switch/`, generate a staged router
config, validate it, and apply it with `scripts/apply-router-config.py`. Histories
stay in their existing WebUI/OpenCode storage; an engine/checkpoint change can
require prompt reprocessing.

Filled simultaneous 64K and 512K contexts for both GPU models remain separate
required allocation, cache-retention and throughput tests.
