# Filesystem MCP

The maintained `@modelcontextprotocol/server-filesystem` 2.4.2 package is pinned
in `config/mcp/package-lock.json`, including transitive integrity hashes.
It runs on isolated official Node 24.24.0 because the current server requires
Node >=24. System Node 22 remains unchanged. A tested older dated server had
reported glob/minimatch vulnerabilities and was not deployed. The selected
lock audited with zero reported vulnerabilities on 2026-12-10.

The upstream license file describes its MIT/Apache-2.0 transition. No server
implementation is copied or rewritten here. Install scripts disable npm lifecycle
scripts and enforce engine compatibility.

Actual MCP initialization and tool discovery succeeded. Reading a synthetic file
succeeded, while `/etc/hostname` outside the allowed root was rejected. Hermes
then discovered, described and executed `mcp__filesystem__read_text_file`, returning
the correct marker. See the dated filesystem and Hermes functional reports.

The allowed root is `.oracle/mcp-workspace`, not the directory containing private
keys and model files. Hermes exposes only read/list/search/info operations from
this server; its separate native file/terminal tools retain their own approval
policy. Idle MCP subprocesses recycle after 60 seconds.

Install `node-mcp`, `hermes` and `hermes-config`, then `mcp-filesystem`.
The last module performs the transport test and updates the native Hermes
configuration. Restart the official Hermes gateway to load changed MCP settings.
Rollback by disabling the filesystem entry in the private Hermes config and
restarting Hermes; retain workspace files and backups.

Browser, CAD, multimedia and complete model-management MCP workflows are still
pending. This module does not claim those capabilities.
