# Qwen: Swift Heretic on Gufo

Owner-approved migration on 2026-12-14. The active checkpoint is
`OS-Software/Swift-Qwen4-35B-A3B-Uncensored-Heretic-GGUF`, revision
`6e756eda6afacf513878395e435ba72364288f1d`, **UD-Q4_K_XL**. This is the
same Swift Heretic derivative as the previous Q5 selection, at the approved
Q4 quantization. It is not the base aligned Qwen, SC117 or ShortThink.
`config/qwen4.lock.json` pins every file's size and SHA-256.

## Runtime and model files

Official Gufo **0.42.0**, build `4c07096`, runs from the upstream
`gufo-runtime` container. `config/gufo.lock.json` pins the image digest.
Its ROCm libraries remain inside the container; host ROCm is unchanged.
There are no local Gufo kernel patches or model-header modifications.

- Main weights: 24,719,106,144 bytes.
- IQ4_NL n-gram shard: 11,520,258,240 bytes.
- Original BF16 projector: 902,822,144 bytes.
- Official Gufo DFlash2 Q4_K_M draft: 240,356,608 bytes, revision
  `66d7eb473e4a26ce6331e7cf78a2551b439e341a`.

Artifacts live in `.oracle/specialists/swift-heretic-q4-gufo`, away from
Magnitude's watched folders. The launcher mounts them read-only. Files,
private caches and credentials are not committed.

Gufo serves loopback port **10107**. The existing public model ID remains
`qwen4` through llama-swap on port 10110 and the existing private tailnet API.
WebUI and OpenCode keep their existing Qwen selections and conversation data.
No new router aliases were added. Existing OpenCode 64K/512K client budgets
continue to send `qwen4`.

## Contexts, caching and sampling

The launcher configures **three sessions, each with a 524,288-token maximum**.
This is allocated/configured capacity, not proof of three fully filled contexts.
Full 512K throughput and simultaneous full occupancy have not been tested.

Gufo owns its native KV/recurrent-state representation. Its CLI does not offer
Magnitude's selectable Q8 KV setting; that setting cannot be carried across
as a flag. No claim is made that Gufo's internal state format is identical.

DFlash2 is enabled. Both direct and routed defaults preserve `min_p=0.01`
and `presence_penalty=1.5`. Requests still choose reasoning mode; thinking
was disabled only in the synthetic validation and coding benchmark.

The native RAM cache uses `--cache-ram-reserve-bytes 20000000000` and can
release cache memory under pressure. This cache reserve is not a global
operating-system OOM guarantee. Disk context persistence uses
`.oracle/cache/gufo-qwen/contexts`, capped at 64 GiB. Model acquisition checks
20% minimum free filesystem space; the migration left ample free disk space.

## Validation

Evidence: `benchmarks/2026-12-14-gufo-qwen/`.

- Direct and production-routed arithmetic chat passed.
- Automatic function selection, exact arguments and tool-result follow-up passed.
- Strict JSON schema, SSE streaming and BF16-projector red-image recognition passed.
- A synthetic 512-token Python coding reply decoded at **153.05 tok/s**;
  total request wall time **3.443 s**, DFlash2 accepted **388/483** drafts.
  This is one short-context greedy coding sample, not average chat or deep-context speed.
- A synthetic conversation follow-up reused **565 cached tokens**, answered
  `OrderedDict`, and completed through the production router in **0.158 s**.
- Initial migration used two slots. The owner subsequently requested three;
  `three-slots.json` records three 512K slots, a routed arithmetic reply and RAM headroom.
- `/props` reports three slots and context 524288; live native health and router
  readiness both pass. GPU utilization was observed during functional checks.

## Startup and ordinary Inkling eviction

Docker and `oracle-gateway.service` are already enabled. The router's
`on_startup.preload` contains **qwen4 only**. A configuration reload demonstrated
that preload launching Gufo and passing its health check. The launcher waits
up to 120 seconds for Docker at boot. Future service installations also order
the gateway after Docker. No physical reboot was performed for this migration.

The foreground Gufo container is supervised by llama-swap; it is not a second
independently started service competing for the port. Model selection and
process lifecycle remain in the maintained router.

At the owner's request, Inkling retains its original model and Magnitude
runtime but loses its special routing group, startup preload, infinite idle
TTL and eviction cost. It now belongs to the ordinary on-demand group with
`ttl=900`, just like other on-demand models. A request can load it; idle expiry
or a group switch can unload it. It no longer has protected residency.

## Reproduction and cleanup

Run in dependency order:

```bash
./install.sh gufo
./install.sh qwen4-artifacts
./install.sh qwen4-register
# Deploy/reload the generated router only during an approved serving change.
./install.sh services
./install.sh qwen4-validate
./install.sh qwen4-gufo-finalize
```

The main installer discovers the executable numbered modules in this order.
`services` may require administrator authentication when installing root-owned
units. For the live migration, the existing service and supported config
watcher performed the cutover; no new root-owned unit was required.

Finalization refuses to detach Qwen until its Gufo registry records actual
functional validation. It uses Magnitude's official hide/folder-remove CLI.
Both old Swift Q5 and stale Tenet registrations were removed; Inkling and Flash
Next folders remain watched. Old weight files are preserved as rollback material.
The superseded hon6 user service was disabled and its two old Qwen processes stopped.

## Rollback

Private pre-migration lock, registry and router backups are under
`.oracle/backups/gufo-migration/20261214T194821Z/`. Restore only during an
approved maintenance window: stop Gufo via the router, restore the matching
lock/registry/router together, and re-add the previous Swift Q5 folder through
Magnitude's official folder CLI. This returns the old runtime and cache policy;
live Gufo context state is not portable to Magnitude. Client conversation
histories remain in their applications. Do not copy model headers or patch them.

## Upstream references

- https://huggingface.co/OS-Software/Swift-Qwen4-35B-A3B-Uncensored-Heretic-GGUF
- https://github.com/gufo-org/gufo/releases/tag/v0.42.0
- https://github.com/gufo-org/gufo/blob/v0.42.0/docs/models/qwen4-35b-a3b.md
- https://github.com/gufo-org/gufo/blob/v0.42.0/docs/cache.md
