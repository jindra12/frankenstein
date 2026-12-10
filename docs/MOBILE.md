# Mobile access — Android and Apple

Two supported paths; both keep inference private on the tailnet. No public
exposure, no router changes.

## Path 1: Tailscale + Open WebUI (recommended)

1. Install **Tailscale** from the Play Store or App Store and sign in with the
   same tailnet account as the server.
2. Open `https://oracle-prague.tail07fa76.ts.net/` in the browser.
3. Apple: Share → **Add to Home Screen** to use it as a PWA.
   Android: browser menu → **Install app** (Chrome PWA).
4. Log in with the local OpenCode/WebUI account. Voice, files and model
   selection work as on desktop.

## Path 2: API clients from anywhere

Any OpenAI-compatible app can use the private endpoint while on the tailnet:

- Base URL: `https://oracle-prague.tail07fa76.ts.net:8444/v1`
- Models: `qwen4`, `inkling`, and the registered specialists.
- Authentication: Tailscale identity (private Serve); no extra API key needed
  on tailnet devices.

## Notes

- The phone only needs the Tailscale app; nothing is installed on the server
  for mobile.
- If the server is off, Wake-on-LAN or the Tapo P110 socket recovers it.