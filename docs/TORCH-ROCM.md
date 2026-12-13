# Isolated AMD PyTorch runtime

AMD's ROCm 7.14 compatibility matrix and PyTorch installation guide were checked
for gfx1151 and Python 3.14. The environment uses PyTorch 2.12.0+rocm7.14.0,
torchvision 0.27.0+rocm7.14.0 and torchaudio 2.11.0+rocm7.14.0, with the
`device-gfx1151` extras. Dependencies and artifact hashes are frozen in
`config/torch-rocm.requirements.txt`, resolved using pinned uv 0.13.13.

The isolated environment is `.oracle/runtimes/torch-2.12.0-rocm7.14.0`.
System Python and the Hermes environment are unchanged. The installer detects
the Strix Halo PCI device and rejects unsupported hardware instead of silently
installing another GPU bundle. The launch uses AMD's documented
`TORCH_BLAS_PREFER_HIPBLASLT=1` setting.

Actual float32, float16 and BF16 HIP matrix multiplication passed on the Radeon
8060S/gfx1151. The runtime reports HIP 7.14.60850 and 68,719,476,736 bytes of
GPU device memory, reflecting the current fixed 64GiB BIOS reservation.
This verifies GPU computation, not a 100GiB allocation or image generation.
See the dated PyTorch benchmark.

ComfyUI 0.48.0 source is downloaded and checksum pinned; its dependency
resolution previously hit AMD's HTTP 403 response for a package absent from
that index. Update (2026-12-13): ComfyUI 0.48.0 was confirmed to start
successfully on the pinned torch-ROCM runtime via `scripts/run-comfyui.sh`
(loopback only), though no persistent service or validated workflows exist
yet. See [media generation diagnosis](MEDIA-GENERATION.md) for the current
integration status and next steps.

Sources:
- https://rocm.docs.amd.com/en/docs-7.14.0/compatibility/compatibility-matrix.html
- https://rocm.docs.amd.com/projects/ai-ecosystem/en/latest/frameworks/pytorch/install.html
- https://repo.amd.com/rocm/whl-multi-arch/

Rollback: preserve configuration and benchmark evidence, and remove only this
isolated environment if necessary. Do not remove system ROCm packages or another
application's environment.
