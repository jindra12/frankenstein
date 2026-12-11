# Stock Magnitude upgrades

Run from this repository as `jan`, without sudo:

```bash
./scripts/upgrade-magnitude.sh
```

This selects the newest stable official CLI release. If that release is
already deployed, it exits successfully without a
reload. To choose a specific release:

```bash
./scripts/upgrade-magnitude.sh 0.3.26
```

The executable Bash pipeline verifies GitHub release asset digests against the
release manifest, checks platform and disk headroom, downloads the official CLI
and engine, keeps private configuration backups, switches the CLI atomically,
and updates only the version pins in the two existing profiles. It waits up to
10 minutes for the router's active requests to finish before gracefully
restarting Qwen and Inkling. Their live in-memory contexts are lost during this
necessary version change; saved client histories remain. It does not reboot or
cancel active requests. New requests can arrive after the idle check, so run an
upgrade between conversations rather than while starting new work.

The pipeline verifies actual native model readiness, routed chat, tool calls,
vision, accepted speculative tokens and concurrent token-boundary requests.
The literal-media-token regression is also checked. Failures stop the script
and retain logs and backups for inspection; they are not labelled successful.

`--stage-only` as the second argument stages and activates the on-disk CLI and
version pins without restarting running model processes. Rerun without this
option to finish. Runtime downloads are cached and checksum-checked on retry.
The main installer remains pinned by `config/magnitude.lock.json`; it does not
silently update to newer releases. The bump pipeline updates that lock for
review and commit.

## Local patches removed

0.3.26 uses the unmodified upstream engine, including upstream's concurrent
launch, APU-memory and draft-management changes. The two Oracle patches, their
source-build module and custom asset installer were removed. Both startup
scripts explicitly unset `MAGNITUDE_ICN_PATH`, preventing an inherited override
from selecting a patched engine. No checkpoint, quantization, projector, draft,
KV-cache, context, sampling or headroom setting is changed by the upgrade.
Historical 0.3.25 reports describe that historical deployment only. Ignored old
build directories remain available for recovery and are not used by startup.

## Recovery

Private snapshots are in `.oracle/backups/magnitude-upgrade/TIMESTAMP/`; they
contain secrets and must never be committed. Each snapshot contains both
profile configurations, both model-settings files, the previous repository lock
and the previous CLI symlink target. The CLI installer also records its prior
version in `~/.magnitude/cli/oracle-previous`.

To return to an earlier **stock** upstream release at an idle boundary, run the
same pipeline with that exact version. This does not reinstate local patches;
older upstream defects may return. If activation failed before reload, existing
processes retain their old mapped executable. Correct the failure and rerun;
do not kill workers or delete their executable files. Test evidence is in
`benchmarks/YYYY-MM-DD-magnitude-VERSION*.json`. Commit the updated lock and
successful evidence after reviewing them.

A deployed release is recorded after both models reach native readiness. This
prevents rerunning the command from repeatedly unloading models if a subsequent
regression test fails. Rerun the standalone validators to repeat tests without
restarting services. The `passed` field in their reports includes all checks;
`functional_passed` separately records ordinary chat/tools/vision/speculation.
Known upstream failures are printed and retained explicitly. Regression failures
return a nonzero exit status even when deployment and ordinary inference succeed.

## 0.3.26 deployment on 2026-12-11

Official source revision: `4df9fb680431bff13e954a5ccfa5dddc2f5b8a7c`.
Official Linux native build: `0.1.0+src.c5c0eb08d1660be97cd7f224`.
Both profiles report that build and use the original checkpoints/settings.
Private snapshot comparisons confirmed that only `pinnedVersion` changed.

Qwen passed arithmetic, a real tool round trip, vision and accepted native MTP.
Its literal vision-marker text test still returns HTTP 400, `model input fields
are misaligned`. This is present in stock upstream source; removing our patches
has not resolved it. No new local engine patch was added.

Inkling initially became ready without its final request configuration. Its
first real request triggered an upstream `Replacement`; the 90-second test
expired and cancellation stopped that loading worker. A subsequent single
`Reply only OK` request was allowed to finish loading and returned `OK`, with
one accepted draft token. Qwen then returned `OK` immediately from its existing
instance. Both instances remained ready without mutual unloading, with roughly
47GiB system RAM available. Both are on Vulkan. See the
[co-residency smoke test](../benchmarks/2026-12-11-magnitude-0.3.26-residency-smoke.json).

At the owner's request, the remaining broad tests were stopped in favor of that
single Inkling prompt and residency check. The initial incomplete test report is
preserved. Full Inkling tool/vision tests and the upstream concurrent row-boundary
regression remain unvalidated on this release. Short prompts do not prove fully
populated simultaneous 64K and 512K contexts. The first cold load included kernel
tuning; reported generation timings exclude that loading delay.

`./scripts/upgrade-magnitude.sh 0.3.26` was rerun and exited successfully without
any reload. Deployment is recorded separately from complete regression success.
