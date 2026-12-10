# Web chat tools

Open [private chat](https://oracle-prague.tail07fa76.ts.net/) while connected
to Tailscale. Start a new chat to receive the updated defaults. Existing chats
retain their own controls; enable **Web Search** there if it was previously off.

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
tools. Git inspection, isolated browser automation, document extraction and
the requested specialist pipelines are the next integrations; a research link
does not imply they have been installed or validated.
