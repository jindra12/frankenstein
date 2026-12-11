# Ryzen AI Max+ 395 unified memory

Validated baseline: 2026-12-09, GMKtec EVO-X2, BIOS EVO-X2S 1.13,
Ubuntu 26.04, kernel 7.0.0-48-generic, Radeon 8060S/gfx1151.
Update 2026-12-11: BIOS UMA now set to 4 GiB and `ttm.pages_limit` staged at
104 GiB (27,262,976 pages); verified live via memory-report.py after reboot.
Linux sees ~125 GB total memory. Original plan text below describes the prior baseline.

## Observed configuration

Linux sees 65,963,515,904 bytes (61.44GiB). Firmware reserves 64GiB as GPU
VRAM. GTT is 32,981,757,952 bytes (30.72GiB). On 4096-byte pages,
`ttm.pages_limit=8052187`, `ttm.page_pool_size=8052187` and
`ttm.dma32_pages_limit=524288`. Run `scripts/memory-report.py` to capture
current values without modifying the system.



## Recommended next configuration, awaiting firmware change and validation

The initial recommendation has been revised after the owner's risk questions:
use **4GiB fixed UMA as the first candidate**, not 512MiB. AMD documents small
UMA reservations, but that does not prove a 512MiB setting works reliably with
this exact firmware and every installed application. The owner plans to reconnect peripherals, but then raised GPU performance
concerns. **No boot memory setting is staged. Keep the current measured profile
until the alternative is explicitly selected for a controlled comparison.**

The candidate Linux ceiling is **96GiB dynamic GTT**:
`options ttm pages_limit=25165824` on 4096-byte pages. Together with 4GiB fixed
UMA this describes theoretical separate pools totaling 100GiB, not a guaranteed
100GiB single allocation or permission to consume both pools concurrently.
The script subtracts the planned fixed reservation and a 24GB OS/interfaces/
operational reserve from estimated recoverable RAM before accepting the plan.
Actual post-boot memory must be measured again.

The hardware-aware `./scripts/unified-memory-setup.sh --plan` prints the proposal
without changing the system. The administrator's `--stage-for-bios-change` mode
writes only its dedicated TTM configuration and regenerates initramfs; it never
reboots or edits BIOS. **Do not run it until physical recovery/BIOS access is
available and the next boot includes the planned UMA change.** The stage/apply
path has not been executed or validated. A later move toward 100GiB dynamic GTT
and a smaller fixed reservation requires separate successful allocation and
application tests; it is not the first boot profile.





## Kernel implementation

In upstream Linux v7.0 `amdgpu_ttm.c`, amdgpu initializes its GTT manager from
`ttm_tt_pages_limit() << PAGE_SHIFT`. A nondefault `amdgpu.gttsize` overrides
that value but emits a deprecation warning. Therefore use `ttm.pages_limit`
for the proposed profile, rather than adding the deprecated override.

`ttm.page_pool_size` limits cached free pages used by the TTM pool; it is not
the GTT allocation limit. Leave it at the measured default initially and measure
reclamation before tuning it. Leave `dma32_pages_limit` unchanged. Updating a
TTM sysfs limit after amdgpu initialized does not resize its existing GTT
manager. Do not unload/reload the GPU driver while serving inference.
No `amd_iommu=off`, CWSR overrides or speculative driver workarounds are needed
by the validated baseline.

## Actual compatibility and allocation results

ROCm 7.14.0-3 executes a verified HIP kernel on gfx1151. HIP device allocation,
mapped host allocation and managed allocation each passed at 1, 4 and 8GiB.
The GPU wrote the complete buffers and CPU samples verified their contents.
Minimum available RAM across all nine cases was 26,413,129,728 bytes.
These are bounded allocation tests, not maximum-capacity or model-throughput tests.
Managed allocation setup at 8GiB took 45.76s versus 1.06s for mapped host memory;
these single observations do not justify assuming every allocation API behaves
equally. The full timings are in `benchmarks/2026-12-09-hip-allocations.json`.





## Rollback

If a later approved change fails, restore the recorded BIOS UMA reservation.
Remove only the installer-created TTM modprobe configuration, regenerate the
initramfs when applicable, and reboot with approval. Preserve existing unrelated
boot options. Use `sudo ./scripts/unified-memory-setup.sh --rollback` for the installer-owned file only. There is currently no TTM change from this project to roll back.

## Primary sources

- [AMD Strix Halo optimization](https://rocm.docs.amd.com/en/docs-7.2.0/how-to/system-optimization/strixhalo.html): small UMA, dynamic GTT, page units and required kernel fixes.
- [Linux v7.0 amdgpu TTM initialization](https://github.com/torvalds/linux/blob/v7.0/drivers/gpu/drm/amd/amdgpu/amdgpu_ttm.c): actual GTT sizing and deprecated override.
- [Linux v7.0 TTM limits](https://github.com/torvalds/linux/blob/v7.0/drivers/gpu/drm/ttm/ttm_tt.c) and [page pool](https://github.com/torvalds/linux/blob/v7.0/drivers/gpu/drm/ttm/ttm_pool.c): distinct allocation and cache limits.

Reproduce the allocation baseline with `./scripts/validate-gpu-allocations.sh`
from a login with render-device access. The script compiles the pinned ROCm HIP
probe and records actual results. It does not change boot settings. Individual
cases that cannot allocate are explicitly skipped rather than forced.
