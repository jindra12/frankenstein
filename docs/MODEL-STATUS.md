# Read-only model monitor

From the repository, take one snapshot:

```bash
./scripts/model-status.py
```

Keep monitoring (Ctrl+C exits only the monitor):

```bash
./scripts/model-status.py --watch
```

It samples for three seconds and refreshes about every five seconds. JSON output
is available with `--json`; watch mode emits one JSON object per sample. Optional
`--stalled-after 120` changes the observed quiet-time threshold in seconds.

Every model registered with llama-swap is listed, including inactive specialists.
ComfyUI is listed in the same table automatically. Its row shows running and
queued renders, sampled CPU use, process RAM and GPU-mapped RAM. Those memory
figures may overlap. A running queue item is not proof of render progress.
ComfyUI remains visible if the model router is unavailable.
The table shows active request counts, oldest request age, total response bytes,
bytes added during the sample, and the number of possibly stalled requests.
RAM availability and GPU busy percentage are system-wide observations.

- `loading`: router startup or native residency reports loading.
- `streaming`: more than 64 response bytes added during the sample. This is
  transport activity, not verification of generated tokens or useful answers.
- `low-byte activity`: small updates may be keepalive heartbeats.
- `waiting / quiet`: active requests without output progress in the sample.
- `possibly stalled`: no response-byte growth observed for the configured
  threshold. This does not establish a deadlock; prefill, a queue, or a
  nonstreaming request can also be quiet. Heartbeats can mask a stalled model.
- `idle / ready`: no active requests. Native Qwen/Inkling logs supplement the
  router's process state; other models' weight residency is not independently
  verified.
- `unloaded`, `inactive`, `failed`: model residency or router state says so.

A long request is not immediately labelled stalled on the first observation.
Watch mode or subsequent invocations accumulate observations in the private
`.oracle/model-status-state.json`. Only hashed request identifiers, byte counts
and observation timestamps are persisted. Headers, client addresses, prompts,
responses, credentials and histories are not retained. The monitor never sends
inference, load, unload, cancellation, restart or training commands. It does not
need sudo. Host sandbox restrictions may require allowing local HTTP access.

Run protocol/status regressions with:

```bash
python3 tests/test_model_status.py
```

## Shutdown and reset

Run the existing shutdown/reset command without arguments:

```bash
./scripts/clear-queue.sh
```

It stops ComfyUI and its workers, cancels client/model requests, and unloads
router-managed model runtimes. Live model contexts and unfinished renders are
discarded; saved conversations and completed files remain. ComfyUI stays stopped
until explicitly started or the next boot. It uses the service control group;
there are no broad process-name kills or background pollers.

The existing inference restart helper also stops ComfyUI automatically when
performing a restart. Its status mode includes ComfyUI through the same watcher.
Read-only status/help commands do not stop anything. Qwen readiness after restart
uses Gufo health instead of waiting for obsolete Magnitude log markers.

Owner correction, 2026-12-15: ComfyUI belongs in these existing commands by
default. No separate ComfyUI-only command or extra opt-in parameter is required.
