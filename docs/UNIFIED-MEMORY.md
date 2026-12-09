# Ryzen AI Max+ 395 unified memory

Validated baseline: 2026-12-09, GMKtec EVO-X2, BIOS EVO-X2S 1.13,
Ubuntu 26.04, kernel 7.0.0-48-generic, Radeon 8060S/gfx1151.
No firmware, boot parameters or live TTM parameters were changed. No reboot occurred.

## Observed configuration

Linux sees 65,963,515,904 bytes (61.44GiB). Firmware reserves 64GiB as GPU
VRAM. GTT is 32,981,757,952 bytes (30.72GiB). On 4096-byte pages,
`ttm.pages_limit=8052187`, `ttm.page_pool_size=8052187` and
`ttm.dma32_pages_limit=524288`. Run `scripts/memory-report.py` to capture
current values without modifying the system.

The 64GiB firmware reservation prevents CPU workloads and the NPU from using
that portion as ordinary Linux RAM. Raising a mapping limit cannot recover it.
The BIOS reservation must be reduced to recover that memory.

## Recommended next configuration, awaiting firmware change and validation

Select a **512MiB fixed UMA reservation** if this BIOS offers it. AMD explicitly
recommends a small reservation such as 0.5GB for Strix Halo. If unavailable,
record the actual choices and use the smallest supported reservation; 2GiB is
an acceptable candidate. The exact menu path for EVO-X2S 1.13 has not been
verified, so no guessed menu sequence is prescribed. Photograph/record the
current setting before changing it. Keep IOMMU and the NPU enabled.

After Linux sees the recovered RAM, evaluate a **96GiB dynamic GTT ceiling**:
`options ttm pages_limit=25165824` on 4096-byte pages. This is a candidate
ceiling, not a validated host setting, a reservation or permission to consume
96GiB concurrently. Recalculate for the actual page size and recovered memory.
Do not apply this profile while the current 64GiB firmware carve-out remains.
An explicit administrator installation step and an approved reboot are still
required; the installer does not silently stage or activate it.

Every model allocation must retain at least **20,000,000,000 bytes** of actual
available Linux RAM, after accounting for CPU/NPU models, KV caches, transient
buffers, web services and existing reservations. A mapping ceiling alone does
not enforce headroom. The scheduler must admit against live RAM and serialize
or evict workloads when necessary. The current service slice is a further
aggregate memory bound, not a complete reservation scheduler. Swap is emergency
capacity and is not included in the admission budget.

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

Magnitude 0.3.23 Vulkan inference with Inkling and llama.cpp v1.1.1 CPU inference
with MiniCPM5 are validated on the current partition. The two-family benchmark
showed 1.51–1.58x aggregate speedup over sequential execution, GPU busy up to
98%, CPU process use up to 1623%, with more than 50GB available RAM. That run
preceded simultaneous NPU residency. FastFlowLM 1.0.15 separately passed actual
GPT-OSS inference on XDNA2 with unlimited memlock. Concurrent CPU/GPU/NPU
inference and all runtimes after a small-UMA change remain unvalidated.

The proposed GTT profile requires repeating physical Vulkan enumeration,
Magnitude image/tool inference, HIP allocations, CPU inference, NPU inference
and concurrent throughput/reclamation tests after reboot. Neither BIOS support
nor success under the existing partition proves success under that profile.

## Rollback

If a later approved change fails, restore the recorded BIOS UMA reservation.
Remove only the installer-created TTM modprobe configuration, regenerate the
initramfs when applicable, and reboot with approval. Preserve existing unrelated
boot options. There is currently no TTM change from this project to roll back.

## Primary sources

- [AMD Strix Halo optimization](https://rocm.docs.amd.com/en/docs-7.2.0/how-to/system-optimization/strixhalo.html): small UMA, dynamic GTT, page units and required kernel fixes.
- [Linux v7.0 amdgpu TTM initialization](https://github.com/torvalds/linux/blob/v7.0/drivers/gpu/drm/amd/amdgpu/amdgpu_ttm.c): actual GTT sizing and deprecated override.
- [Linux v7.0 TTM limits](https://github.com/torvalds/linux/blob/v7.0/drivers/gpu/drm/ttm/ttm_tt.c) and [page pool](https://github.com/torvalds/linux/blob/v7.0/drivers/gpu/drm/ttm/ttm_pool.c): distinct allocation and cache limits.

Reproduce the allocation baseline with `./scripts/validate-gpu-allocations.sh`
from a login with render-device access. The script compiles the pinned ROCm HIP
probe and records actual results. It does not change boot settings. Individual
cases that cannot retain headroom are explicitly skipped rather than forced.
