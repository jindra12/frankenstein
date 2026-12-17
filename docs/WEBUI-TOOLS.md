# Web chat tools

Open [private chat](https://oracle-prague.tail07fa76.ts.net/) while connected
to Tailscale. Refresh the browser once after installation to load updated account
settings. The owner's **Web Search: Always** preference applies to existing and
new chats, including chats whose local search button was previously off.

The deployed Open WebUI 0.14.0 uses its supported Native function-calling mode.
Its built-in `get_current_timestamp`, `search_web` and `fetch_url` tools have
executed successfully through real WebUI chats with both Qwen and Inkling.
The test verifies returned timestamps, fetched page text and actual search
results, rather than accepting a model's claim that it used a tool.
See [functional evidence](../benchmarks/2026-12-10-webui-native-tools.json).

Native categories for files, knowledge, history, notes, skills, task lists,
clarification and visualizations are also enabled. Enabling a category does
not mean every operation in it has passed an end-to-end test. Assistant creation
of model entries and executable server tools stays disabled; this prevents
another accidental model such as Prague Weather.

Examples:

- “Read this URL and cite the relevant passage.”
- “Search for tomorrow's weather in Prague and include the forecast date.”
- “What time is it in Prague? Use the time tool.”
- “Read the complete attached chapter, including its ending. Paginate if needed.”

Installation: `./install.sh webui-tools`. Configuration uses the supported
WebUI admin API and preserves unrelated model defaults. Package dependencies
are hash-pinned in `config/webui-tools.requirements.lock`; the optional official
MCPO bridge is isolated from model runtimes. No custom gateway is introduced.

Rollback: the original model-default settings are saved privately at
`.oracle/backups/webui-native-tools-model-defaults.json`; restore their contents
through the same `/api/v1/configs/models` admin endpoint. Chats and files remain
in the existing persistent WebUI data directory.

Research sources:

- [Official tools and built-in categories](https://docs.openwebui.com/features/extensibility/plugin/tools/)
- [Native web search and URL fetching](https://docs.openwebui.com/features/web-search/)
- [Native MCP integration](https://docs.openwebui.com/features/extensibility/mcp/)
- [Official Git MCP server](https://github.com/modelcontextprotocol/servers/tree/main/src/git)
- [Official Playwright MCP](https://github.com/microsoft/playwright-mcp)

Use the native capabilities above before adding overlapping community Python
tools. Git inspection uses the official `mcp-server-git==2026.12.5`, with an independent
hash-locked Python environment and native Streamable HTTP on loopback port
10130. `./install.sh mcp-git-webui` installs its owner systemd service (existing
linger required), enables startup without login, verifies MCP execution and
registers WebUI's native connector. Status and staged/unstaged diffs work in
this SHA-256 repository. The server's GitPython-based history/object reader
fails on SHA-256 refs; log/show and all write operations are excluded from the
WebUI tool filter. The service also has a read-only filesystem view. This
connector reads the Oracle server repository, not a browser device's files.

Disable it with `systemctl --user disable --now oracle-mcp-git.service` and
remove Oracle Git in WebUI Admin Settings / Integrations. Previous connector
settings are backed up privately in `.oracle/backups/webui-connectors-before-git.json`.

The official Playwright MCP 0.0.86 is installed on isolated Node 24.24.0 with
Playwright 1.66.0-alpha-2026-11-18 and Chromium revision 1255. Its native MCP
listener is loopback-only on port 10131 and starts through the owner's lingering
systemd manager. Chromium's sandbox is explicitly enabled; exact executable
AppArmor profiles permit its user namespaces without changing the system-wide
restriction. An outer user-service filesystem namespace prevented Chromium's
sandbox from starting on this Ubuntu host, so that extra layer is not enabled.
The anonymous automation browser uses a separate workspace and shares browser
state between this owner's tool calls. WebUI exposes navigation, snapshots,
waiting, screenshots, tabs, console and network inspection; it excludes arbitrary
evaluation/Node code, form filling, clicking and uploads. This is page reading,
not an authenticated personal browser or a general terminal.

Installation: run the administrative `scripts/playwright-system-setup.sh` for
the pinned system libraries and AppArmor policy, then `./install.sh playwright-webui`
as the installation owner. Actual JavaScript-only text was retrieved from a
test SPA through the production MCP service, and external HTTPS navigation
passed. A model-driven browser chat is a separate verification step.
Stop/remove startup with `systemctl --user disable --now oracle-playwright.service`
and remove Oracle Browser under WebUI Admin Settings / Integrations. Previous
connectors are saved in `.oracle/backups/webui-connectors-before-playwright.json`.
The optional AppArmor policy can be unloaded by an administrator with
`apparmor_parser -R /etc/apparmor.d/oracle-playwright`; restore its previous
file from `/var/lib/oracle/backups/playwright` if one existed. Do not remove
shared library packages without checking other applications' dependencies.

Document extraction and specialist pipelines remain separate integrations.

Reviewed text-only instruction skills live in `config/webui-skills/`.
`./install.sh webui-skills` imports them through WebUI's native Skills API and
verifies exact content readback. They cover web research and citations, complete
document pagination, dates, Git review, and private notes/task lists. They add
instructions for existing tools, not executable Python plugins. Models can
discover them through `view_skill`; inspect or disable them in Workspace / Skills.

## Interactive charts (2026-12-16, oracle_models v1.9.36)

`make_chart(data_json, filename)` builds self-contained Plotly HTML (CDN-loaded,
dark theme; zoom/hover/pan/legend) from {kind: bar|line|scatter|pie|area|heatmap,
title, x, series:[{name,y}]} and attaches it as a downloadable/openable file with
an inline markdown link. Validated end-to-end in-process (file upload + link).
For fully custom visuals the model can still use the native render_visualization.

## MiroThinker research loop (2026-12-17, oracle_models v1.9.38)

MiroThinker-1.7-mini is an agentic RL model: plain chat completions surface its
raw `<use_mcp_tool>` scratchpad XML as the "answer". `run_specialist(task='research')`
now runs a real harness loop (up to 8 rounds): it parses each emitted tool call and
executes it host-side — `google_search` via SearXNG (`127.0.0.1:8888`, format=json),
`scrape_and_extract_info` via direct URL fetch + HTML strip — feeding results back in
`<tool_response>` blocks. MiroThinker rarely stops emitting tool calls on instruction,
so when the loop ends on one, the accumulated evidence is re-submitted as a clean
single-shot prose request; if that still fails, qwen4 synthesizes the collected
evidence. Final answers are always prose, never scratchpad XML. Validated end-to-end
in-process.

## Specialist unload rule (2026-12-17, oracle_models v1.9.42)

The CPU specialists — **MiroThinker** (llama-server, port 10121) and **Hy-MT2**
(llama-server, port 10122) — must NOT stay resident once research/translation work
is finished (owner directive). The WebUI exposes `unload_specialists()` which pkills
both servers by port; the chat model is instructed via the `run_specialist` docstring
to call it after the last specialist use. Console sessions follow the same rule in
the deep-research skill (`.github/skills/deep-research/SKILL.md`, step 4).
