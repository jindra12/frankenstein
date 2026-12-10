# Accessing Oracle of Prague

## Connect a new device

Install [Tailscale](https://tailscale.com/download) on your desktop, laptop,
iPhone/iPad or Android device. Sign in with the **same Google account used for
this server**, and turn the connection on. Keep Tailscale connected while using
these private addresses. No router changes or public inference ports are needed.

If the address reports `NXDOMAIN`, first check that Tailscale is connected to the
correct account and that its DNS/MagicDNS settings are enabled.

## Web chat

Open **https://oracle-prague.tail07fa76.ts.net/**.

Sign in with the owner account created in Open WebUI. This account's password is
the one you chose in the browser; it is **not** the OpenCode password. Chats,
accounts, uploads and indexes persist in `.oracle/webui-data` on the server.
Choose a model in the model selector. Enable **Web Search** in the chat controls
for internet searches; the local SearXNG connection is configured.

Available context capacity and response speed depend on the selected runtime.
An uploaded document is stored whole, but retrieval may select excerpts. The
native file-reading tool returns up to 50,000 characters by default and supports
pagination. For a full-chapter review, ask the model to read every page and check
the ending rather than assume a retrieved excerpt is the whole file.

## OpenCode in a browser

Open **https://oracle-prague.tail07fa76.ts.net:8443/** while connected to Tailscale.

- Username: `opencode`.
- Password: stored privately on the server at
  `/home/jan/frankenstein/.oracle/secrets/opencode-password`.

Read the password in your server terminal:

```bash
cat /home/jan/frankenstein/.oracle/secrets/opencode-password
```

Enter it only into your client or the private browser login. Do not put it in
Git, a URL, a screenshot or a chat message. OpenCode sessions and configuration
persist under `.oracle/opencode`. The service operates on the server's files.

## Terminal access without installing anything on your device

Use the SSH connection you already use for this server. In that server terminal:

```bash
cd /home/jan/frankenstein
./scripts/opencode.sh --server http://127.0.0.1:4096
```

That opens the official terminal interface and reads its password automatically.
Your device only needs its existing SSH client. To do it in one step, replace
`YOUR_EXISTING_SSH_HOST` with the server address you normally SSH to:

```bash
ssh -t jan@YOUR_EXISTING_SSH_HOST 'cd /home/jan/frankenstein && ./scripts/opencode.sh --server http://127.0.0.1:4096'
```

## OpenCode terminal on the server

```bash
cd /home/jan/frankenstein
./scripts/opencode.sh --server http://127.0.0.1:4096
```

The repository launcher reads the stored password automatically and runs the
official pinned OpenCode 2.5.1 client. No separate login or service-start command
is needed during normal operation.

## OpenCode terminal on a new Linux or macOS device

With Node.js/npm installed, use the normal official package-manager install:

```bash
npm install -g @opencode/cli@2.5.1
```

This is OpenCode's [official npm installation](https://opencode.ai/docs/), pinned
to the same version as the server. No downloaded Bash installer or manual
checksum procedure is needed. Connect Tailscale, then connect the terminal
client to `https://oracle-prague.tail07fa76.ts.net:8443`.

In Bash, enter the server's OpenCode password without displaying it or saving it
in shell history, then connect:

```bash
read -rsp 'OpenCode password: ' OPENCODE_PASSWORD
printf '\n'
export OPENCODE_PASSWORD
opencode --server https://oracle-prague.tail07fa76.ts.net:8443
unset OPENCODE_PASSWORD
```

On Windows, the browser interface works without installing a terminal client.
The Linux instructions also apply inside WSL with functioning Tailscale access.
Server-side OpenCode already has the local inference provider configured; new
clients do not need a separate model API key.

## API and credentials

The authenticated OpenAI-compatible inference endpoint is
`http://127.0.0.1:10110/v1` **on the server**. Its persistent key is in
`.oracle/secrets/oracle-api-key`. It is not exposed publicly. For a remote API
client, use an SSH tunnel over your existing SSH connection:

```bash
ssh -N -L 10110:127.0.0.1:10110 jan@YOUR_EXISTING_SSH_HOST
```

Point the client at `http://127.0.0.1:10110/v1` on your own device and supply the
API key privately. `/v1/models` lists currently registered models. Registration
does not imply every model is resident: the maintained llama-swap router starts
and evicts runtime processes on demand.

## Startup and troubleshooting

OpenCode, WebUI, the inference router, private networking, search and Docker are
configured to start at boot. Models and contexts are loaded on demand so the
20GB operational RAM reserve can be preserved. A cold power-cycle test has not
yet been performed; no reboot has been authorized.

Check service state on the server:

```bash
systemctl status oracle-opencode oracle-webui oracle-gateway oracle-private-network oracle-search --no-pager
```

The scripted administrative setup is `sudo ./scripts/core-startup-setup.sh` from
this repository. It installs the persistent configuration; it is not required
each time you use the system. See [STARTUP.md](STARTUP.md) and
[VALIDATION.md](VALIDATION.md) for validation details and remaining limitations.

Chat history is private local data. Codex history migration into OpenCode has
not yet been completed. Keep `.oracle` and `/var/lib/oracle` in your private
backup plan; Git deliberately excludes credentials, histories and model weights.
