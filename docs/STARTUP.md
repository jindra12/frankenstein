# Unattended startup and private access

The owner executed `sudo ./scripts/core-startup-setup.sh` successfully on
2026-12-09. It installs and enables the inference services, authenticated API,
private network and persistent web chat. All six units independently reported
`enabled`; web health and HTTPS through the server's private network passed.
A physical power-cycle/cold-boot test has not been performed. Do not reboot
without approval.

| Unit | Function | Local endpoint |
|---|---|---|
| oracle-magnitude | GPU inference, on-demand model residency | 127.0.0.1:10100 |
| oracle-minicpm5 | CPU llama.cpp + DSpark | 127.0.0.1:10101 |
| oracle-gpt-oss | XDNA2 FastFlowLM, unlimited memlock | 127.0.0.1:10102 |
| oracle-gateway | Authenticated installed-model API | 127.0.0.1:10110/v1 |
| oracle-private-network | Persistent userspace Tailscale | Private network |
| oracle-webui | Persistent Open WebUI v0.14.0 | 127.0.0.1:3000 |

Use `sudo ./scripts/core-startup-setup.sh` to reproduce deployment. Individual
modules `services` and `open-webui` are registered with `install.sh`; Tailscale
binaries are installed before dependent services. Initial Tailscale login and
account-level HTTPS approval are interactive account operations, already done
for this server. They are not repeated on each boot. State, account database,
JWT secret, API keys, model artifacts and caches persist under ignored
`.oracle/`; no credentials or model weights belong in Git.

Inference services use unprivileged owner processes, render/video groups,
restart policies and an aggregate memory slice. Docker/containerd are enabled;
web chat uses a digest-pinned image with persistent data and restart policy.
A narrow polkit policy lets the owner start/stop/restart only these dedicated
units. The gateway can request managed backend startup when an endpoint is
unavailable. Full resource arbitration, context restoration and automatic model
eviction remain separate unfinished work. OpenCode and Hermes are not yet
installed; this document does not claim their startup is complete. Every newly
installed interface must receive equivalent persistent startup configuration.

## Connect from desktop or phone

Install the [Tailscale client](https://tailscale.com/download) on each client,
sign in to the same account, and connect it. Signing into the website alone
does not connect the client device. Then open the private HTTPS address shown
by `tailscale serve status` (the server uses `.oracle/tailscale.sock`).
The current address is https://oracle-prague.tail07fa76.ts.net/.
Create the initial owner account in the web interface once. Keep its password
out of chat and Git. The local database retains the account and chat history.

NXDOMAIN usually means the client is not using the connected tailnet's
MagicDNS. Check the client connection, account and DNS acceptance. At initial
owner testing, server MagicDNS was enabled but there were no client peers.
Server-side HTTPS success does not prove a separate client is connected.

Only private Serve is configured; Funnel is disabled. Router and SSH settings
were preserved. Tailscale is WireGuard-based but uses hosted coordination; it
is an explicitly selected alternative after the owner requested a free HTTPS
service without an existing reachable endpoint. It does not complete the
original fully self-hosted WireGuard/per-device independent PSK requirement.

## Diagnosis and rollback

`systemctl status oracle-gateway oracle-magnitude oracle-minicpm5 oracle-gpt-oss
oracle-private-network oracle-webui` shows service state. A running process is
not proof of model readiness: run the installed endpoint validation modules.
The gateway requires the key in `.oracle/secrets/oracle-api-key`; never print
it in logs. Embeddings and complete Responses API conformance remain pending.

To stop deployment, stop/disable only the corresponding Oracle units; preserve
`.oracle/webui-data`, model artifacts and secret files for recovery. Removing
containers must not delete the data directory. Removing Tailscale Serve does
not change SSH or router rules. Unrelated xfs_scrub CPUAccounting warnings from
systemd verification originate in Ubuntu units and did not reject Oracle units.

The first managed Magnitude launch failed because its CLI consults a user
service manager even in foreground mode. The corrected unit sets XDG_RUNTIME_DIR
and DBUS_SESSION_BUS_ADDRESS, depends on user@UID.service, and the installer
enables user lingering. The installer also clears stale failure counters before
starting corrected units. After correction, real Inkling chat, tools, structured output, SSE and vision
passed through the managed gateway; minimum available RAM was 31.95GB.
The owner also confirmed access from a connected Tailscale client.
