# Gufo Qwen / Chonk switching — staged, not activated

Owner instruction: configuration edits only; do not start, stop, reload or test
models/services. This change has not been activated. The watched live
`.oracle/llama-swap.json` is unchanged. An unwatched preview is at
`.oracle/llama-swap.next.json`. No reboot or restart was performed.

At the next owner-initiated router start, `scripts/run-llama-swap.sh` applies
`scripts/prepare-gpu-switch-startup.py` before starting its listener. The helper
refuses if the router port is already in use; it cannot hot-reload a live router.
It backs up configuration under `.oracle/backups/qwen-chonk-switch/` and:

- Restores `qwen4` to the separate, digest-pinned Gufo 0.42.0 container on 10107.
- Keeps the existing Swift Heretic UD-Q4_K_XL weights, BF16 projector and DFlash2
  draft. Their existing paths are retained; no weights or headers are changed.
- Preserves three 512K Qwen slots, approved sampling values, and disk context cache.
  No fixed RAM reservation is restored.
- Removes Qwen registrations/watch folders from Magnitude configuration without
  deleting weights. Inkling and Flash Next registrations remain.
- Preloads Qwen only. Chonk remains installed with its three 512K Q8 slots,
  native tool template and 64K/256K/512K frontend profiles, with no boot preload.
- Places Qwen and Chonk in the same native llama-swap `gpu-primary` group with
  `swap: true`. That group retains its existing Flash Next member. Requesting
  one member unloads the other before loading the requested model. No separate
  kill daemon or custom proxy is introduced.
- Applies Qwen as the local Copilot and WebUI default through native configuration
  commands/APIs when WebUI becomes ready. Existing chat selections are retained.

Switching models discards the unloaded runtime's live KV caches; saved chats
remain. A later request reloads the selected model. Other groups keep their
existing routing behavior.

The main config generator and Chonk registration script preserve this policy on
future installs. Gufo's installer is enabled again by Qwen's runtime target.

This supersedes the earlier Chonk-primary / Magnitude-only-Qwen deployment notes
in CHONK.md. Files were reviewed and Python syntax parsed. No inference, runtime
validation, client API calls, service commands or activation were performed for
this change. Functional switching and cold boot therefore remain untested.

Upstream group semantics:
https://github.com/mostlygeek/llama-swap/blob/v280/docs/config.example.yaml
(`swap` switches members within a group; persistence does not prevent that switch).

Recovery: before activating, keep the current tracked/live router configuration.
To undo the staged policy, restore the previous router launcher/generator files
from Git. Backups produced on the next start retain the previous router and
Magnitude settings. Never restore an unrelated old configuration wholesale.
