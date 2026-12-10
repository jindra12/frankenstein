# Codex conversations in OpenCode

The five local Codex histories have been imported into the server's OpenCode
project. Verification through native OpenCode exports found **no missing visible
messages**: 211 message instances, including the inherited parent context in one
fork. Originals are preserved. A synthetic imported conversation was continued
by Inkling and correctly recalled its verification code.

## Import onto the computer where you work

The importer is a **terminal command**, not an AI/MCP tool named
`session-import`. There is no need to find an import tool in the agent catalog
or convert exports into database rows. OpenCode 2.5.1 includes
`opencode session import`; check with `opencode session import --help`.
If the command is missing, install the same official version as this server:
`npm install -g @opencode/cli@2.5.1`, then reopen the terminal and run
`opencode --version`. A different OpenCode executable earlier in PATH must not
be mistaken for this pinned CLI.

With Tailscale connected, run this from a terminal in your local repository to
import the main verified conversation snapshot directly from the private site:

```bash
opencode session import --directory "$PWD" https://oracle-prague.tail07fa76.ts.net/static/codex-main.json
```

Then continue it locally:

```bash
opencode --session ses_62c917a4aaba50ac952fe1fdb79631cb
```

An OpenCode agent can invoke that same command through its shell tool, subject
to the client's normal approvals. Do not write directly to its session database.
The published file is an existing native export; it is not raw Codex JSONL.

Finish [client setup](ACCESS.md), then open a terminal in your **local repository**.
The migrated histories can be copied over the private tailnet and imported using
OpenCode's own local importer:

```bash
wget -O /tmp/oracle-codex-history.zip https://oracle-prague.tail07fa76.ts.net/static/codex-history.zip && unzip -o /tmp/oracle-codex-history.zip -d "$HOME/.local/share/oracle-codex-imports"
```

```bash
for history in "$HOME/.local/share/oracle-codex-imports/"*.json; do opencode session import --directory "$PWD" "$history"; done
```

Now run `opencode` and select the imported conversation from the local session
list. The main installation conversation's latest exported snapshot can also be
opened directly after import:

```bash
opencode --session ses_62c917a4aaba50ac952fe1fdb79631cb
```

These commands keep OpenCode's tools and repository access on **your computer**.
They do not attach to the OpenCode service running on Oracle. The private ZIP
contains conversation data and is reachable only from the owner's tailnet.

The direct URL import was tested in a fresh local OpenCode profile using the
native CLI. Its re-export retained every one of the source snapshot's 150
visible user/assistant messages and assigned the imported session to the test's
local working directory. Private HTTPS download returned the identical native
export. This server uses userspace Tailscale, so the URL importer itself was
tested against the same file on loopback; a home client's MagicDNS depends on
its normal Tailscale connection. No claim is made that your home installation
has been remotely inspected. The snapshot is not a live synchronization feed.

## Server-side copy and source index

A verified copy also exists in the Oracle server's OpenCode store. Its full
private source-to-session index, including later snapshots, is:

```bash
cat /home/jan/frankenstein/.oracle/migrations/session-migrate/INDEX.md
```

## Migrate another Codex conversation

Run this **on the server**. Install the pinned migration tool if needed:

```bash
cd /home/jan/frankenstein
./install.sh session-migrate
```

List available local rollout files:

```bash
find "$HOME/.codex/sessions" -type f -name '*.jsonl'
```

Import one file by replacing the example path with an actual file from that list:

```bash
./scripts/migrate-codex.sh --source /absolute/path/to/rollout.jsonl
```

Or import all local histories:

```bash
./scripts/migrate-codex.sh --all-local
```

For histories from another computer, copy its selected rollout files to a private
directory on the server using your existing SSH/SCP connection, then use
`--source`. A fork also needs its referenced parent rollout under the selected
Codex home's `sessions` directory. `CODEX_HOME` can select that copied store.

## Tools and preservation

Conversion uses the existing **[session-migrate](https://github.com/xhluca/session-migrate)
0.13.0** package, pinned by wheel checksum, with no third-party Python
dependencies. Import and verification export use **OpenCode's own `session
import` and `session export` commands**. The Bash wrapper orchestrates those
tools; no custom converter or history service is deployed.

The tool's explicit `--target-cli-version 2.0.22` selects its supported flat
OpenCode transfer schema. The actual importer is OpenCode **2.5.1**; native
import/export and continuation were tested on that version. This does not claim
that the migration tool's separate native-transfer command supports 2.5.1.

One Codex fork used `history_base` with an exact parent byte boundary. Standard
`head` and `jq` materialized that prefix plus the child records into a separate
flat snapshot, with contiguous ordinals. Both originals, the parent prefix and
the lineage descriptor are retained. The wrapper refuses unresolved or nested
lineage instead of silently omitting ancestry.

Private files under `.oracle/migrations/session-migrate` include:

- Original source snapshots and SHA-256 inspection records.
- Converted bundles and the maintained tool's loss/warning manifests.
- Native OpenCode exports and visible-text verification reports.
- A consistent SQLite backup of OpenCode from before these imports.

These contain private conversations. Git excludes the entire directory.

## Limits and reruns

This transfers stored conversation snapshots, historical tool context supported
by the converter, and readable messages. It does not transfer a running process,
pending approvals, authentication, installed skills/MCP configuration, or
provider-private/encrypted state. Codex's injected environment record is counted
as harness metadata rather than a visible conversation message. Unsupported
events and transformations are recorded in the maintained tool's manifests.
Attachment/tool replay equivalence is not certified by the visible-text test.

Unchanged sources keep the same target identity and are verified without
creating duplicates. A changed source produces a new snapshot identity and
preserves the previous imported copy. This is **not ongoing synchronization**;
rerun after finishing additional work in Codex. The source must not change in
the middle of a snapshot. All stored history can exceed a model's active context;
OpenCode may need context compaction when continuing long sessions.

## Rollback

Original Codex sessions were never edited or deleted. To remove an imported
copy, use OpenCode's native `session delete SESSION_ID` for that specific copy
after checking the private index. Do not remove all OpenCode sessions. The
pre-import database backup is an additional recovery artifact; restore it only
with OpenCode stopped and after backing up any newer OpenCode work.
