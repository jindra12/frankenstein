# Tailscale over SSH (console only)

Use this when setting up tailnet access from a remote SSH session with no
browser.

## On the server

```bash
# One-time login prints a URL; open it on any device or copy the URL
sudo tailscale up
# Or non-interactively with a pre-generated auth key:
# sudo tailscale up --authkey tskey-...

tailscale status          # confirm connection and hostname
tailscale serve status    # shows the private HTTPS mappings (443, 8444)
```

If SSH has no browser, `tailscale up` prints a login URL; open it on your
phone/laptop and approve.

## On the phone/laptop client

1. Install the Tailscale app, sign in with the same account.
2. Use `https://oracle-prague.tail07fa76.ts.net/` (WebUI) or
   `https://oracle-prague.tail07fa76.ts.net:8444/v1` (API).

## Useful console commands

```bash
tailscale ip -4           # local tailnet address
tailscale ping oracle-prague
sudo tailscale logout     # detach if ever needed
```

Keep SSH and the T-Mobile router untouched; Tailscale adds no public listener.