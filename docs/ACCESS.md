# Oracle access: Ubuntu terminal setup

Run steps 1–3 on the **new Ubuntu device** you want to use as a client.
The server is already installed. No downloaded Bash installer is required.

## 1. Install Tailscale

```bash
sudo apt update
sudo apt install -y ca-certificates wget
. /etc/os-release
oracle_ubuntu_codename=${UBUNTU_CODENAME:-$VERSION_CODENAME}
wget -qO- "https://pkgs.tailscale.com/stable/ubuntu/${oracle_ubuntu_codename}.noarmor.gpg" | sudo tee /usr/share/keyrings/tailscale-archive-keyring.gpg >/dev/null
wget -qO- "https://pkgs.tailscale.com/stable/ubuntu/${oracle_ubuntu_codename}.tailscale-keyring.list" | sudo tee /etc/apt/sources.list.d/tailscale.list >/dev/null
sudo apt update
sudo apt install -y tailscale
sudo systemctl enable --now tailscaled
```

This adds Tailscale's official Ubuntu package repository and installs its normal
APT package. The Ubuntu 26.04 `resolute` repository/key URLs were checked.
[Official repository instructions](https://pkgs.tailscale.com/stable/).

## 2. Install OpenCode

```bash
sudo apt install -y nodejs npm
sudo npm install -g @opencode/cli@2.5.1
opencode --version
```

The version should be `2.5.1`. This uses the
[official OpenCode npm package](https://opencode.ai/docs/).

## 3. Connect to the server

First connect your new device to Tailscale:

```bash
sudo tailscale up
```

Open the login URL it prints. Sign in with the **same Google account used for
Oracle**, and approve this device. Then check the connection:

```bash
tailscale status
```

You should see `oracle-prague` in the device list. Leave Tailscale connected.

Next get your OpenCode password. Run this command in your **existing SSH
terminal on the Oracle server**, not on the new client:

```bash
cat /home/jan/frankenstein/.oracle/secrets/opencode-password
```

Copy that password privately. Back in the **new Ubuntu device's terminal**,
set it once for the current terminal and permanently for future terminals:

```bash
read -rsp 'OpenCode password (one-time setup): ' OPENCODE_PASSWORD
echo
export OPENCODE_PASSWORD
sudo sed -i '/^OPENCODE_PASSWORD=/d' /etc/environment
printf 'OPENCODE_PASSWORD="%s"\n' "$OPENCODE_PASSWORD" | sudo tee -a /etc/environment >/dev/null
sudo sed -i '/^export OPENCODE_PASSWORD=/d' /etc/bash.bashrc
printf 'export OPENCODE_PASSWORD=%q\n' "$OPENCODE_PASSWORD" | sudo tee -a /etc/bash.bashrc >/dev/null
```

Paste the password at the prompt and press Enter; it stays hidden. This stores
it system-wide in `/etc/environment` and loads it automatically for every new
Ubuntu Bash terminal through `/etc/bash.bashrc`. Other applications inherit the
system environment after your next sign-in. These files remain on your client;
no actual password is stored in this repository.

Now, and in every future terminal, connect with just:

```bash
opencode --server https://oracle-prague.tail07fa76.ts.net:8443
```

OpenCode opens in your terminal, connected to the server's local models,
sessions and files. The username is `opencode`, the client's default. You do not
need to copy the password again, configure a model-provider account or buy a
separate API subscription. If you rotate the server password, repeat only this
one-time password setup with the new value.

## Chat and browser access

While connected to Tailscale:

- **Web chat:** https://oracle-prague.tail07fa76.ts.net/
- **OpenCode in a browser:** https://oracle-prague.tail07fa76.ts.net:8443/

Web chat uses the owner account/password you created in Open WebUI. OpenCode
uses username `opencode` and the password from the server file above. These are
different passwords. For internet lookup, enable **Web Search** in the chat
controls; local SearXNG is configured.

## Use the server terminal directly

No client installation is needed if you use your existing SSH connection. Once
logged into the server:

```bash
cd /home/jan/frankenstein
./scripts/opencode.sh --server http://127.0.0.1:4096
```

The server launcher reads its password automatically.

## API

The server's authenticated model API is `http://127.0.0.1:10110/v1`. The private
key is stored in `/home/jan/frankenstein/.oracle/secrets/oracle-api-key`.
Inference ports are not publicly exposed. To use the API from another device,
keep your existing SSH connection and create a tunnel:

```bash
ssh -N -L 10110:127.0.0.1:10110 jan@YOUR_EXISTING_SSH_HOST
```

Configure the client with `http://127.0.0.1:10110/v1` and supply the API key
privately. `/v1/models` lists registered models; they load on demand.

## Startup, troubleshooting and persistence

OpenCode, WebUI, the model router, private networking, search and Docker are
boot-enabled. Normal use needs no physical login or startup commands. A cold
power-cycle test has not yet been performed; no reboot has been authorized.

- `NXDOMAIN`: check that Tailscale is connected to the same account and accepts
  tailnet DNS settings.
- Authentication error: use the OpenCode password, not your Google/SSH/WebUI
  password.
- On the server, inspect service state with:

```bash
systemctl status oracle-opencode oracle-webui oracle-gateway oracle-private-network oracle-search --no-pager
```

Persistent chat data is under `.oracle/webui-data`; OpenCode sessions/config are
under `.oracle/opencode`; credentials are under `.oracle/secrets`. Never commit
these directories. Codex history migration remains unfinished.

The administrative deployment script is `sudo ./scripts/core-startup-setup.sh`
from this repository. It is not required every time you use the system. See
[STARTUP.md](STARTUP.md) and [VALIDATION.md](VALIDATION.md) for deployment details
and current validation limits.
