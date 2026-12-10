# Oracle of Prague — Turnkey Installation

## 1. Installation workflow

Use the existing Git repository to install and configure the local AI infrastructure.

For every component:

1. Verify the exact source, dependencies and hardware compatibility.
2. Create a dedicated Bash installation script.
3. Execute the script and resolve errors.
4. Verify actual functionality.
5. Mark the script executable using `chmod +x`.
6. Register it with the main `install.sh` in dependency order.
7. Document the validated version and configuration.
8. Commit the successfully tested module to Git.

Scripts must be modular, idempotent, version-pinned and hardware-aware. The main installer must support complete installation, individual components and resuming interrupted installations.

Use exact implementations and checkpoints, not ambiguous alternatives. Never commit credentials or model weights.

## 2. System configuration

Current hardware:

- GMKtec EVO-X2.
- Ubuntu Server 26.04 LTS.
- Ryzen AI Max+ 395.
- Radeon 8060S.
- XDNA2 NPU.
- 128GB RAM.
- 2TB NVMe.

Install and configure ROCm, Vulkan, XDNA2 drivers, Docker, Docker Compose and required dependencies.

Configure dynamic GPU memory allocation, 64GiB emergency swap, low swappiness, 20GB RAM headroom and 20% minimum free SSD space.

Detect hardware automatically to preserve installer portability.

## 3. Inference engines

- Magnitude as the primary LLM runtime.
- llama.cpp for models requiring it.
- FastFlowLM for NPU inference.
- Specialized inference pipelines for models requiring dedicated runtimes.
- ComfyUI ROCm and stable-diffusion.cpp Vulkan.

Configure SSD expert streaming, n-gram streaming, predictive caching, asynchronous prefetch, dynamic contexts and supported speculative decoding.

Do not install Halogen.

## 4. Primary models

| Processor | Model | Configuration |
|---|---|---|
| GPU | Inkling-2-Mini-Unbound v3.1 Prime | Q4_K_M, BF16 projector, DFlash2 |
| GPU | SC117 Qwen4-35B-A3B Abliterated | GSQ-RCO IQ3_XXS, P3 rank-2, projector, native MTP, SSD Engram |
| GPU | SC117 Qwen3.8 Flash Next 125B-A6B Abliterated | GSQ-RCO IQ3_S, Q8 MTP, projector, SSD n-gram |
| CPU | MiniCPM5-15B-A2.5B Abliterated | Q4, DSpark, expert prefetch |
| CPU | Nanbeige 4.1 3B Heretic | Q6_K |
| CPU | MiniCPM-V 4.6 Abliterated AND Disinhibited | Q8, Q8 projector |
| NPU | istitov/GPT-OSS-20B-heretic-ara-v4-NPU2 | Q4NX + MXFP4 |

Verify actual inference, acceleration, auxiliary files and tool-calling functionality.

## 5. Context and memory management

Configure:

- Inkling: 1×64K conversation and one 1M deep session.
- Qwen4: 1×64K conversation and one 1M deep session.
- Flash Next: 256K.
- MiniCPM5: 512K.
- Nanbeige: 256K.
- MiniCPM-V: 256K.
- GPT-OSS: 32K initially.
- MiroThinker: 256K.

Use Q8 KV caches, dynamic model residency, SSD context persistence, shared histories and automatic model eviction.

Configure Flash Next expert offloading within the 20–40GiB range according to measured performance and available memory.

Do not keep every model and context resident simultaneously. Validate context limits and benchmark actual throughput.

## 6. Specialist models

Install through their appropriate compatible runtimes:

- MiroThinker 1.7 Mini Heretic, mradermacher i1-GGUF Q5_K_M — deep research.
- Hy-MT2-30B-A3B Uncensored Heretic Q5_K_M — translation.
- voidsip Gemma-4-26B-A4B abliterated QAT Q4_0.
- mrfakename Ling-3.2-Air Abliterated Q4_K_XL with adapter.
- PaddleOCR-VL — document extraction and OCR.
- Molmo 3 4B Q8 with BF16 spatial heads — geometry, depth, segmentation and tracking.
- Unlimited-SVG Q8_0 with BF16 encoder — editable SVG.
- TRELLIS.2 4B oxide-lab Q8_0 with F16 components — textured 3D and PBR materials.

Load specialists on demand and preserve their specialized functionality.

## 7. Multimedia

Install and configure:

- FLUX 3 Klein Q8 with abliterated Q6_K encoder.
- Harsha001 LTX-2.5-22B Uncensored ROCmFPX Q4 with Heretic Q8 encoder.
- AMD Hummingbird-XT 5B.
- Alpha Gen.
- OmniVoice — TTS, voice cloning and dubbing.
- YuE — music generation.

Use dedicated pipelines and isolated dependencies where required. Verify actual generated outputs. Load models on demand.

## 8. AI council

Implement four independent reasoning families with explicit hardware assignments:

| Model | Processor | Runtime | Role |
|---|---|---|---|
| Inkling | Radeon 8060S GPU | Magnitude | General reasoning, orchestration and synthesis |
| Qwen4 | Radeon 8060S GPU | Magnitude | Advanced reasoning, coding and analysis |
| MiniCPM5 | Ryzen AI Max+ 395 CPU | Magnitude | Independent reasoning and alternative solutions |
| GPT-OSS | XDNA2 NPU | FastFlowLM | Independent mathematical reasoning and code verification |

Use Qwen3.8 Flash Next on the GPU for heavyweight reasoning, arbitration and escalation.

Support independent initial solutions, adversarial debate, mutual verification and final synthesis.

Dynamically schedule workloads across CPU, GPU and NPU, accounting for shared memory bandwidth, available RAM and the 20GB operational headroom.

Inkling and Qwen4 share the GPU. MiniCPM5 and GPT-OSS execute on their respective assigned processors.

Verify actual processor utilization and benchmark concurrent execution against sequential execution. Validate MiniCPM5 compatibility with Magnitude before deployment.

## 9. Agents and interfaces

Install and integrate:

- **Hermes Agent:** orchestration, delegation, research, MCP discovery, skills and scheduling.
- **OpenCode:** repositories, terminal, Git, tests, IDE integration and persistent sessions. Support Codex history migration.
- **Open WebUI:** shared histories, model selection, files, multimodal interaction, voice and desktop/mobile PWA.
- **OpenAI-compatible API:** chat completions, responses, models, embeddings, streaming, tools, structured outputs and API keys.

## 10. MCP

Configure MCP integrations for:

- Chrome Browser, DevTools and Playwright.
- Filesystem, terminal and Git.
- Web search and research.
- Vision, screenshots and document processing.
- Unlimited-SVG.
- Blender and FreeCAD.
- Multimedia generation and processing.
- Model acquisition and dynamic resource management.

Integrate these with Hermes and compatible clients. Validate actual tool discovery and execution.

Use separate browser profiles, sandboxing, prompt-injection protection and sensitive-action approval.

### Model management MCP

Implement a dedicated model management MCP server accessible to Hermes, Qwen4, Inkling and other tool-capable models.

Expose tools for:

- Discovering and searching available models.
- Checking architecture, quantization, licensing and runtime compatibility.
- Downloading and installing new specialist models with owner approval.
- Registering models with the appropriate inference engine and unified API.
- Dynamically loading models into memory.
- Unloading models and releasing their allocated memory.
- Saving and restoring conversation contexts.
- Querying available RAM, GPU memory, NPU resources and SSD capacity.
- Selecting appropriate processors and inference engines.
- Running inference through newly loaded specialist models.

Allow agents to acquire additional capabilities on demand rather than requiring every specialist model to be installed in advance.

Enforce the 20GB RAM headroom and 20% minimum free SSD space. Validate model provenance, checksums and compatibility before installation.

Integrate model management with the central resource scheduler to prevent conflicting allocations and out-of-memory failures.

Persist successfully installed models in the model registry and generate corresponding reusable Bash installation modules for approved additions to the Git repository.

Validate the complete workflow through actual MCP tool calls: discover, install, load, execute inference, unload and verify memory reclamation.

## 11. Local RAG

Install and integrate Crawl4AI, SearXNG, Qdrant, embeddings, reranking, incremental indexing and source citations.

Keep private data local.

## 12. Networking and recovery

Configure self-hosted WireGuard with per-device keys and independent 256-bit preshared keys.

Provide private HTTPS, local authentication, firewall isolation and international access from desktop, iOS and Android.

Do not expose inference ports publicly. Preserve existing SSH connectivity and do not modify the T-Mobile router.

Configure and verify automatic Docker and service restart, Wake-on-LAN, hardware watchdog where supported, headless startup and Tapo P110 remote power recovery.

Install Wireshark for network diagnostics.

## 13. Learning

Integrate Songe idle-time LoRA, Unsloth, Letta memory and Hermes skill learning.

Support Qwen4/Inkling mutual distillation, personalized lessons and Flash Next as teacher.

Preserve original checkpoints and abliteration. Prevent catastrophic forgetting and training-data poisoning.

## 14. Deliverables

Maintain the main executable installer, modular executable Bash scripts, version-pinned configurations, model registry, functional tests, benchmark results, documentation and rollback procedures.

Verify each component before marking it complete. Document incompatible or unavailable components without silently substituting models.

Commit every successfully validated installation module as an independent Git milestone.

The deliverable is both a functioning local AI infrastructure and a reusable turnkey installation repository.
