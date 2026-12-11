# Magnitude 0.3.25 and the local inference patch

The owner authorized upgrading Magnitude while preserving the local inference
patch. The official CLI release is pinned in `config/magnitude.lock.json`:
source commit `d732395002ec400fcaace34d5ada23d726f6d81a`, CLI archive SHA256
`bba88754f4fb0b35defea16105926ad88f61c605381f839ef4c44674efc703ce`.
Release: <https://github.com/magnitudedev/magnitude/releases/tag/%40magnitudedev%2Fcli%400.3.25>.

The preexisting source tree at `.oracle/builds/magnitude-src` contains an
uncommitted change to `inference/engine/src/planning.rs`: raise the non-CUDA,
non-Metal launch admission ceiling from 512 to 1,024 rows. This addresses the
reported 513-row admission error. Stock 0.3.25 still uses 512. The change is
preserved in `config/patches/magnitude-vulkan-launch-1024.patch`, with regression
tests for 512, 513, 1,024 and 1,025 rows and updated existing admission tests.
The original source tree and its patch remain untouched.

`./install.sh magnitude-inference-patch` builds the exact release source plus
this patch with the source-pinned Rust 1.91.1 toolchain and locked Cargo
dependencies, runs the boundary tests and prepares an independent installation
under `.oracle/runtimes/magnitude-inference/0.3.25-oracle-launch1024/`.
Its `provenance.json` records the source commit, patch checksum, binary checksum
and native build identity. Magnitude's supported `MAGNITUDE_ICN_PATH` variable
selects its `installation.json`. Official release binaries remain untouched;
the startup scripts refuse to fall back silently if the patched installation
is missing. API version 2 and the Linux x86_64 target are checked on installation.

Installer order is CLI, canonical CLI activation/configuration, patched
inference installation, isolated profile preparation. Applying a new runtime
requires an idle model-process restart; live KV caches do not survive that
restart. No BIOS, driver, headroom, model checkpoint, context-size or drafter
change is part of this deployment. The existing 64K client aliases and 512K
native context settings are retained.

Private pre-upgrade configurations are in
`.oracle/backups/magnitude-0.3.25/`. For rollback, wait for an idle router before
restoring those configurations and the prior startup scripts from Git, then
restart the model processes. Restore the prior CLI link only if it changed.
The original patched source is retained for rebuilding the previous custom
engine. Never roll back by overwriting an executable that is currently running.

Functional evidence is recorded separately in
`benchmarks/2026-12-11-magnitude-0.3.25.json`; a build or version check alone
does not validate chat, tools, speculative decoding or full-context residency.

The build requires Git, Cargo/rustup, Rust 1.91.1, the native build dependencies
already installed on this host, and GNU strip. The module invokes
`cargo +1.91.1` explicitly so the global default compiler cannot change the
runtime build. It checks RAM and disk headroom before compiling.

The owner also requested exactly two Qwen-only request overrides:
`min_p=0.01` and `presence_penalty=1.5`. These are supplied by the maintained
router's `filters.setParams`, including the `qwen4-deep` alias. Temperature,
top-p, top-k, repetition penalty and all Inkling sampling settings are retained.
These settings are a loop mitigation, not proof that all repetition is eliminated.

Deployment validated on 2026-12-11: both native servers and workers execute
this patched binary on Vulkan. Qwen's native MTP and Inkling's original
DFlash2 remain bound and accepted 127 and 209 draft tokens across the checks.
Both passed arithmetic, a real tool/result round-trip, red-image recognition
through their projectors and code generation. Short code-generation decode
rates were 56.54 and 54.44 tokens/s respectively; these are synthetic samples,
not full-context throughput benchmarks. Both still select fixed 524,288-token
native contexts and retain their 65,536-token client conversation aliases.

Private before/after comparisons confirmed that all per-model settings are
identical and both application configurations differ only in their version pin
(where necessary). The live router diff contains exactly the two requested
Qwen sampling parameters. Full separate 64K+512K populated-context retention
remains a separate, unproven requirement.

The complete inference layout also needs the official planner-data bundle and
native runtime libraries. `scripts/magnitude-inference-assets.py` installs only
those assets from the checksum-pinned 0.3.25 inference archive, preserving the
custom binary. The planner bundle checksum is pinned separately. Existing
identical binaries/assets are retained on reruns, preserving live executable
mappings. The asset helper and complete patched module were rerun successfully.
