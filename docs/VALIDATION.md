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

System setup executed successfully by the owner in the host terminal, including
the approved LVM growth. Independently rechecked from this session:

- Root filesystem 1,965,172,678,656 bytes; about 1.79TB available afterwards.
- `/swap-oracle` active, 64GiB, root-owned mode 600; original 8GiB swap retained.
- Swappiness 1. Docker and containerd active and enabled at boot.
- Docker 29.1.3-0ubuntu4.1; Compose 2.40.3+ds1-0ubuntu1.
- Mesa 26.2.4-1ubuntu1~26.04.1; Vulkan tools 1.4.341.0+dfsg1-1;
  actual RADV STRIX_HALO / Radeon 8060S enumeration passed in owner terminal.
- Wireshark/TShark 4.6.4-1 installed; TShark binary runs.
- XRT libxrt2 1:2.21.75+dfsg-4 installed; NPU execution pending.

System setup pins direct Ubuntu packages; transitive dependencies are resolved
by apt and recorded under `/var/lib/oracle/packages-installed.txt`, not fully
locked yet. Headless Vulkan prints expected DISPLAY/XDG warnings; it enumerated
the physical GPU as well as llvmpipe. Shader execution remains untested.

Magnitude canonical headless layout installed under `~/.magnitude/cli/0.3.23`.
Config pins 0.3.23, disables automatic updates and external network access, and
stores models under this repository's ignored `.oracle/models`. API live at
127.0.0.1:10100. With refreshed render-group access, the live hardware query
detects the Radeon 8060S Vulkan backend. This is detection, not inference proof.

**Confirmed council blocker:** Magnitude 0.3.23 rejects the upstream
MiniCPM5-15B-A2.5B Q4_K_M architecture `minicpm5_moe`: `no registered model
family recognizes architecture "minicpm5_moe"`. The check uses upstream GGUF
revision `9f0e57b2c67d789c4d746ea10090653fa37886c9` to test architecture support;
it is not a substitution for the requested abliterated checkpoint. The requested
CPU/Magnitude council assignment is not deployable with this runtime release.

## Completed live inference checks

The owner authorized a compatible CPU runtime for MiniCPM5 after the Magnitude
architecture rejection, preferably with disk-backed weights. The exact chosen
checkpoint is `mradermacher/MiniCPM5-15B-A2.5B-Uncensored-GGUF` Q4_K_M,
derived from mondk's directional-ablation model. The manifest pins its revision
and checksum. This preserves the requested abliterated model family and Q4
configuration; it does not replace it with the unmodified OpenBMB checkpoint.

- llama.cpp v1.1.1 at `1579b02545274244eb159d204218d8dfab37baf0` built with
  GNU 15.2.0, native CPU kernels and GPU backends disabled. Actual CPU inference
  passed chat arithmetic, forced function arguments, strict JSON schema and SSE
  streaming. Q8_0 K/V caches, mmap, 16 threads, one 4096-token test slot, and
  the pinned OpenBMB DSpark draft are active. 512K is a target, not validated.
- Source review confirms Linux mmap and OS reclaim of file-backed weights.
  No Magnitude-style predictive expert cache or asynchronous expert-streaming
  implementation was enabled for MiniCPM5. DSpark draft acceptance was observed
  on the abliterated target; sustained speed is recorded separately.
- Inkling **v3.1** Q4_K_M, BF16 projector and DFlash2 files all passed pinned
  checksums. Magnitude recognized architecture `inkling2_loop`, bound DFlash2,
  and serves a configured 65,536-token window on Radeon Vulkan. Chat, tools,
  strict JSON schema, streaming and image-color recognition passed. Peak GPU
  busy was 92% in the initial functional run. This does not fill/test all 64K
  tokens or validate the requested 1M session.
- Synthetic functional reports are committed under `benchmarks/`; private
  runtime files and model weights stay under ignored `.oracle/`.

## Accelerator correction and validation

The first ROCm phase exposed missing HIP development headers. It also exposed
unconstrained host dependencies that apt selected from 7.14.1. The installer now
locks the complete 32-package AMD dependency closure at **7.14.0-3**, including
runtime/LLVM development packages, verifies every downloaded SHA-256, records
apt version preferences, and uses an `_apt`-writable public download cache.
The corrected host-terminal rerun passed a real gfx1151 HIP kernel with copied
results checked on the CPU. The standalone test also passed independently from
this session. No DKMS or kernel replacement was performed.

FastFlowLM **1.0.15** and libxrt-npu2 **1:2.21.75+dfsg-4** installed. The initial
8MiB memlock ceiling blocked NPU validation. The installer now sets render-group
PAM memlock limits to unlimited and applies them immediately to validation.
The owner's rerun passed: XDNA2 aie2p, 8 columns, firmware **1.1.2.65**, amdxdna
**0.7**, memlock infinity. GPT-OSS actual NPU chat, tool calls, strict JSON and SSE also passed; see the committed functional benchmark.

The two-family warm benchmark uses 256 output tokens per model, two trials and
alternating sequential order, then simultaneous requests. Reports include actual
token counts, wall times, runtime timings, GPU busy, per-process CPU use and
minimum available RAM. It does not represent the complete four-family council.

Core startup deployment, private HTTPS checks and remaining cold-boot/client checks
are recorded in [STARTUP.md](STARTUP.md). The measured memory allocation baseline
and unapplied firmware/TTM candidate are recorded in [UNIFIED-MEMORY.md](UNIFIED-MEMORY.md).

## Chat regression correction

The original 4096-token MiniCPM5 smoke-test slot was insufficient for WebUI
requests (a 7,509-token request failed). Its service now allocates a native
524,288-token slot with Q8 K/V, DSpark and a 24GB startup admission budget.
Actual greeting, negation, history recall and concise explanation checks passed.
A 16,234-token prompt retained its verification code, with 16,238 occupied
sequence tokens and no truncation. First content for this long CPU prompt took
623.37 seconds; the full request took 627.71 seconds. This verifies allocation
and a larger prompt, not full 512K prefill throughput. The allocated CPU service
used about 18.1GB before temporary prefill buffers. Full residency alongside
other engines must therefore be admitted dynamically on the current BIOS split.

Qwen4 passed GPU chat/tools/JSON/SSE/vision with native MTP acceptance. See
[QWEN4.md](QWEN4.md). The three-processor benchmark results are in
[UNIFIED-MEMORY.md](UNIFIED-MEMORY.md), including the trial without speedup.

An earlier GPT-OSS regression failed a history-format check (`Maple)` instead
of `Maple`). The requested checkpoint has since passed eight synthetic cases
through deployed conservative sampling defaults. The earlier failed result is
retained in the dated report; it does not describe the current profile.
Weights and tokenizer were not replaced. See the committed GPT-OSS quality
reports and `config/gpt-oss-chat-profile.json`; broader language-quality and
long-context evaluation remain pending.

## Tailnet forwarded-host correction

Magnitude initially rejected inference forwarded with the tailnet Host header
with HTTP 421 while network.enabled was false. Its bundled remote-access guide
was checked, then network access was enabled with bind=127.0.0.1 and the exact
private tailnet hostname in allowedHosts. A synthetic completion through actual
private HTTPS returned TAILNET_READY without a client API password. This tests
the complete route, beyond model discovery or a loopback-only completion.
