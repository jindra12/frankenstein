# Exact Qwen4 checkpoint and runtime

The requested SC117 IQ3_XXS abliterated GSQ-RCO core is pinned in
`config/qwen4.lock.json`, together with the upstream Q8 n-gram table and BF16
projector. All three SHA-256 checks passed on 2026-12-09. P3 rank-2 ablation is
baked into the SC117 core; no additional adapter is applied. Original weights
are preserved unchanged. The companion shard name is a symlink to the verified
n-gram table; `configure-qwen4.py` reproduces it without overwriting an existing
file. No arbitrary model-repository Python patcher is executed.

Magnitude 0.3.23 recognizes `qwen4exp`, the IQ3_XXS local variant and embedded
MTP heads. The model metadata reports mixed quantization (including IQ3_S);
this does not change the checksum-pinned IQ3_XXS artifact choice. The configured
conversation window is 65,536 tokens. 1M context and SSD n-gram placement are
not yet validated. The placement estimate currently reports device residency
rather than SSD lookup residency, so metadata alone does not satisfy SSD Engram.

Use `./install.sh qwen4-artifacts` then `./install.sh qwen4-register` to reproduce
artifact acquisition and runtime registration. These steps alone are not proof
of inference or specialized feature compatibility.

Actual GPU inference passed chat, function arguments, strict JSON, SSE and
BF16-projector color recognition. GPU busy reached 100%; minimum available RAM
was 30,941,155,328 bytes. Native MTP accepted 29/29 draft tokens in the forced
tool test and 6/6 in the structured-output test. Full 64K and 1M prompts remain
untested. No optional MTP patch was needed or applied.

The gateway exposes `qwen4` only after functional validation. WebUI discovers
that alias from `/v1/models`. Refresh its model selector after installation.
The report records long request wall times (160–223s) despite subsecond text
runtime timings; the GPU runtime replaced models during testing. The measured
generation timings must not be presented as end-to-end chat latency. Loading
and optimizing a different GPU model is substantial work on this configuration.
