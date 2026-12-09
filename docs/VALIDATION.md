# Validation record

2026-12-09; initial repository `3b6a170`. No requested model is installed or
validated. No inference throughput has been measured.

Observed host:

- Ubuntu Server 26.04.1 LTS, kernel 7.0.0-48-generic, x86_64; EVO-X2.
- Ryzen AI MAX+ 395, 16 cores / 32 threads.
- MemTotal 65,963,515,904 bytes (61.4GiB); existing swap about 8GiB.
- GPU PCI 1002:1586 bound to amdgpu; reported VRAM 68,719,476,736
  bytes (64GiB). GTT about 30.7GiB. Never sum these pools as independent RAM.
- NPU PCI 1022:17f0 bound to amdxdna.
- NVMe about 1.8TiB; root filesystem 105,089,261,568 bytes, initially 83.4GB
  available. Owner approved root growth; not executed.
- GPU/NPU device nodes exist outside sandbox. jan lacks render/video membership.
  Device access and actual acceleration have not passed.
- Swappiness 60. Low swappiness and 64GiB emergency swap not configured.
- Outside-sandbox `sudo -n true` requires interactive authentication. Owner's
  `sudo -v` in another terminal did not authorize this execution context.

Upstream provenance:

- https://github.com/magnitudedev/magnitude — CLI 0.3.23, release commit
  `3fbd80ca2c78e5061b095a500c72466398243fed`. Official x86_64 Linux CLI-only
  SHA-256 `20a1a4f97e9e87089f34ac67669809925582cc53d36f55f11182d3dde47efcde`.
- https://github.com/ROCm/FastFlowLM — 1.0.15 Ubuntu 26.04 package SHA-256
  `a8f01fb3e581bd99b5d726f51725384ea01e63a6498d61a7b5fe2dd44664023f`.
- AMD ROCm 7.14.0 matrix lists Ryzen AI Max+ 395 / gfx1151:
  https://rocm.docs.amd.com/en/docs-7.14.0/compatibility/compatibility-matrix.html
- Requested Inkling v3.1 files:
  https://huggingface.co/nokeepai/Inkling-2-Mini-Unbound-GGUF
- Requested GPT-OSS checkpoint:
  https://huggingface.co/istitov/GPT-OSS-20B-heretic-ara-v4-NPU2

Exact contexts, DFlash2, MTP, DSpark, GSQ-RCO and spatial heads require real tests
on the exact artifact/runtime pair. Flags are not guessed. See the component
catalog for all deployment gaps. Package/CLI checks do not prove inference.

Bootstrap checks executed successfully:

- `./install.sh preflight` and repeated `./install.sh --resume preflight`.
- Resource calculator on the real host, repeated on resume.
- Python unit tests: exact RAM/storage boundaries, one-byte over-allocation,
  existing memory pressure and invalid allocations.
- Unknown component returns exit 2.
- Magnitude archive checksum, flat regular-file archive validation, extraction,
  `--version` (0.3.23), `--help` and bundled CLI documentation.

The system setup script is prepared but has not executed successfully. It pins
direct packages to current Ubuntu archive versions; transitive dependencies are
resolved by apt and recorded after installation, not fully locked yet. It does
not replace the kernel or install ROCm from another Ubuntu release.
