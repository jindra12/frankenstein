---
name: abliteration
description: Abliterate (uncensor / restyle) GGUF or safetensors LLMs with Heretic on this box — refusal removal, slop suppression, sycophancy cuts. Use when asked to "abl", uncensor, de-refuse, or behaviorally modify a model we run.
---

# Model abliteration with Heretic (Oracle of Prague)

Tool: **Heretic** (`p-e-w/heretic`, PyPI `heretic-llm`). Training-free
behavior modification via scorer-guided weight steering — no retraining.
Installed here: **v2.1.0**. Upstream repo is ARCHIVED (still fully functional;
Codeberg mirror exists), so use what's installed and don't expect updates.

## Environment (already installed)

Lives in the shared torch runtime — no separate venv needed:

```bash
P=/home/jan/frankenstein/.oracle/runtimes/torch-2.12.0-rocm7.14.0/bin
$P/heretic --help        # CLI entrypoint
```

Reinstall/upgrade only after checking nothing heavy is rendering:
`uv pip install -U heretic-llm --python $P/python`

## The workflow

1. **Pick a target.** Any HF repo (`Qwen/Qwen3-4B-Instruct-2507`) or local
   GGUF/safetensors path. Long-lived downloads go to `~/downloads/` (persistent
   disk), never /tmp.
2. **Config = what gets changed.** Default config removes refusals
   (censorship). Variants ship in the repo: `config.noslop.toml`,
   `config.nosyco.toml`, `config.nohumor.toml`, `config.terse.toml`. Copy one
   next to your workdir or set `HERETIC_CONFIG_FILE=/path/to/config.toml`.
   1.x configs are NOT compatible with 2.x — see the repo migration guide.
3. **Run it:**
   ```bash
   mkdir -p ~/downloads/abl-<model-name> && cd $_
   HERETIC_CONFIG_FILE=config.toml $P/heretic <model-or-path>
   ```
   Budget ~30-60 min per small model on this GPU (it benchmarks batch size
   first). For big models add `quantization = "bnb_4bit"` in the config to fit.
   Capacity rule: nothing heavy runs concurrently — check queue/RAM first
   (`scripts/model-status.py`, MemAvailable > 20GB), let serving generations
   finish before starting.
4. **Output**: modified safetensors saved locally. The interactive menu offers
   chat test + benchmarks; headless runs just take the saved file. To serve as
   GGUF afterwards: convert → llama-quantize (recipe: docs/MEDIA-GENERATION.md,
   kontext build section — plain transformers arch for LLMs).

## House rules for our stack

- **Never modify headers/metadata of model files** for any reason (owner's
  absolute prohibition applies to Heretic outputs too if hand-editing later).
- Registering the abliterated model in llama-swap/oracle_models still needs
  explicit owner approval per change.
- Naming convention for new entries: keep the "Name [variant] XXK" style.
- Log the run: output dir + config used + a before/after refusal sample.

## Scorers (custom behaviors)

Behavior = combination of scorer plugins (refusal keyword rate, KL divergence,
etc.) co-optimized. Custom scorers: inherit `Scorer` (`src/heretic/scorer.py`),
reference by import path or `file.py:ClassName` in the `scorers` setting.
Examples in the repo's `src/heretic/scorers/`.