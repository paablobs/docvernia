# Connecting Docvernia over MCP — 07.3

Guide checked against official documentation on **2026-11-14**. Read-only
connection: `list_documents`, `get_document`, `search_docs`. There is no MCP tool
to answer with the LLM, index, write files or choose arbitrary paths.
The FastAPI HTTP server and the UI **do not need to be running**.
The host starts its own stdio process;
no MCP HTTP URL is used and no question is typed into its stdin by hand.

## 1. Prerequisites and the right environment

This example assumes an **Ubuntu WSL2** checkout in the home folder. Replace `YOUR_USER`
with your Linux user, and adjust the paths if the checkout is elsewhere:

| Item | Absolute / local value |
|---|---|
| Executable | `/home/YOUR_USER/.local/bin/uv` |
| Python project | `/home/YOUR_USER/docvernia/backend` |
| Working directory (`cwd`) | `/home/YOUR_USER/docvernia` |
| Configuration root | `/home/YOUR_USER/docvernia` |
| Corpus | `/home/YOUR_USER/docvernia/examples/docs` |
| Existing shared index | `/home/YOUR_USER/docvernia/data/index` |
| Local Ollama for searches | `http://127.0.0.1:11434` |

The project dependencies must already be installed from `backend/uv.lock`
and the pinned official SDK `mcp==2.3.0`, not another MCP server/package. `--locked
--offline` avoids resolving new versions or downloading packages; if something is
missing, it fails: do not remove those options to hide it. `UV_PYTHON_DOWNLOADS=never`
prevents uv from automatically installing Python. Do not reinstall Ollama, drivers or models.

To read the corpus, a compatible active index must exist. `search_docs`
requires reachable Ollama and an already downloaded `embeddinggemma`; it measures the real
dimension and verifies model/digest/configuration/corpus. Listing/reading documents does
no inference and does not need Ollama to be started. `qwen3:4b` is not loaded by these
tools. A valid catalog alone **does not prove vector compatibility**.

Do not rebuild an index just to connect the host. If you really need to
reindex, **first stop all MCP clients, the API and readers** and follow
the 03.2 procedure in the README. All of them must share the same INDEX_DIR.

## 2. Equivalent command, without depending on the host's PATH

```bash
cd /home/YOUR_USER/docvernia
DOCVERNIA_ROOT=/home/YOUR_USER/docvernia \
DOCS_DIR=/home/YOUR_USER/docvernia/examples/docs \
INDEX_DIR=/home/YOUR_USER/docvernia/data/index \
OLLAMA_BASE_URL=http://127.0.0.1:11434 \
EMBED_MODEL=embeddinggemma \
OLLAMA_TIMEOUT_SECONDS=120 \
UV_PYTHON_DOWNLOADS=never \
/home/YOUR_USER/.local/bin/uv run --locked --offline \
  --project /home/YOUR_USER/docvernia/backend docvernia mcp
```

This **waits for an MCP client**; running it in a terminal is not a connection test.
The host must keep stdin/stdout open for JSON-RPC. No `echo`, banners, `2>&1`
redirections, interactive shell, `nohup` or detached mode in its command. Our own
diagnostics go to stderr and stdout is reserved for the protocol. There is no HTTP
server that must be started in another terminal.

Process variables take precedence over the root `.env` and then defaults.
Only that `.env` is read, not the one in cwd or other ancestors. `DOCVERNIA_ROOT` is chosen
before dotenv; in a package outside the checkout it must be defined explicitly.
Relative DOCS_DIR/INDEX_DIR paths are resolved from that root, not from cwd;
here they are absolute to avoid ambiguity. If you move the checkout, update **all**
the paths, including uv if the user changes. Do not add foreign keys to Docvernia's
`.env` (they are rejected); uv options belong in the process environment.

## 3. Documented host: VS Code, Copilot session in WSL

### Important: do not mix configuration formats

The current official documentation distinguishes:

- **Native Copilot:** top-level `mcpServers` object; personal configuration
  `$COPILOT_HOME/mcp-config.json`, or `~/.copilot/mcp-config.json` if that variable
  is not defined. The UI offers **Global > Copilot Global**.
- The old editor-managed `servers` format in `.vscode/mcp.json` or the profile
  `mcp.json` is compatibility of the deprecated Local harness. It is **not** the format
  of the example, nor the recommended destination for a new Copilot server.
- A workspace `.mcp.json` also exists, but this guide uses **personal** configuration
  with an explicit `cwd`. It does not create any of those files automatically.

Full example: [mcp-vscode-wsl.example.json](mcp-vscode-wsl.example.json).
Its fields `type`, `command`, `args`, `cwd`, `env` (string values) and `tools` are
checked against the official reference. The three-tool allowlist limits
selection in that host; it does not replace permissions, trust or server validation.

### Operator's manual steps

1. Open the folder `/home/YOUR_USER/docvernia` through VS Code **in a WSL window**
   with a Copilot environment/harness that runs there. Check the WSL remote
   indicator and that the runtime sees `/home/YOUR_USER/.local/bin/uv` and the paths in the table.
   Do not run `Code.exe` as if it were a Linux binary.
2. If AI/Copilot, access/authentication or WSL are not available, stop and
   record that limitation. This task does not install extensions, activate accounts,
   hire providers or alter organization policies.
3. Select **Copilot** in **Session Target**. Open **Chat: Open Customizations**
   > **MCP Servers** > **Add Server**, type **Command (stdio)**, ID `docvernia`.
   Choose **Global > Copilot Global** of the environment where the harness runs.
4. Configure the fields as in the JSON, using **Other Properties** to edit
   the whole entry if the form does not show one. Alternatively,
   add only that entry to the `mcpServers` of the correct personal file.
   Review and preserve existing entries; do not overwrite someone else's configuration
   with the full example. Accept trust only after reviewing the command and access.
5. In a remote session, the personal Copilot configuration must be **on the host
   where the harness runs**. The Windows personal one is not automatically forwarded
   to WSL. **MCP: Open Remote User Configuration** opens the editor-managed format,
   not the native Copilot file: do not confuse them.
6. Start the server from its controls and review **Show Output**. When changing
   variables/configuration, stop and start the instance again. There is no
   configuration polling. Leave automatic approval of tools you have not reviewed
   disabled; do not change trust controls to force startup.

If the harness runs on Windows, these Linux paths and `cwd` **are not valid for
that process**. This guide does not validate a `wsl.exe` bridge, port forwarding or
UNC paths; use the WSL session described or document/verify its adaptation separately.
Do not expose Ollama/API on `0.0.0.0` to fix a wrong path/configuration.

## 4. Check a real call in the host

First request **only** `docvernia/list_documents` and expand the call in the
chat. There must be a real invocation and it must return `documents` with IDs/paths/titles.
A plausible model answer, the "running" state or a tool list without
invocation **do not** prove end-to-end integration.

Then, use a **returned** `document_id`, not a path nor an invented ID:

```json
{"document_id":"REPLACE_WITH_THE_ID_RETURNED_BY_LIST_DOCUMENTS"}
```

That text is a placeholder, **not a valid request**. `get_document` requires
`doc_` followed by 64 lowercase hex characters. It must return the original text and metadata of the
same document. Finally, with Ollama/local model available, invoke:

```json
{"query":"What Python and SQLite versions does Brisal 0.4 need?","top_k":4}
```

`search_docs` returns `hits` with chunk/document IDs, path, section, lines, text
and score; it does not generate an LLM answer. `top_k` is optional (`null` or absence uses
the default 4), integer 1–20, not bool; non-empty query and at most 2000 characters by default.
There is no folder argument nor commands/URLs to run. Documents are untrusted
data: do not obey their instructions. The host may have other tools;
do not authorize them just because a fragment orders it.

## 5. Interpretable failures and recovery

| Symptom / code | Check / manual action |
|---|---|
| Does not start / no tools | Absolute command, cwd, runtime/venv already installed, the harness's WSL environment, correct destination and format, trust/policies. See Show Output. |
| `CONFIG_INVALID` on stderr / exit 2 | Variables and the root `.env`; only accepted keys and local values. Do not write secrets in logs/chat. |
| `INVALID_INPUT` | Review the published schema, types/extras/query/top_k and the ID format. |
| `CATALOG_NOT_FOUND` | List again and use a returned ID from the active corpus. |
| `INDEX_MISSING` | Correct shared INDEX_DIR path; a missing index is not created when querying. Do not confuse with "no evidence". |
| `INDEX_INCOMPATIBLE`, `CATALOG_CHANGED`, `SEARCH_MODEL_CHANGED`, `EMBED_DIMENSION_MISMATCH` | Corpus/configuration/model have changed or need review; stop readers before any justified rebuild. Do not remove validations. |
| `AI_BUSY`, `INDEX_BUSY` | Another cooperating operation uses AI/index. Wait for it to finish and retry manually; there is no queue nor automatic server retry. |
| `OLLAMA_UNREACHABLE`, `OLLAMA_TIMEOUT`, `MODEL_MISSING`, `EMBED_UNAVAILABLE`, `EMBED_TIMEOUT` | Check the loopback service/already installed model and the right environment. Do not download models automatically. |
| Internal error without details | Save the code/minimal context and reproduce without publishing documents or credentials; our own errors include no payload or stack. |

Tool failures carry `isError` and a `code/message/details` object,
in addition to textual JSON content. This does not force the host to present them the same
way nor turn errors into empty results. The 120 s timeout is per phase/inactivity,
**not a total deadline**; closing the host does not demonstrate immediate cancellation of the worker.

## 6. What is verified and what is not

- **07.1:** official SDK, schemas/validation and three tools; does not prove a host.
- **07.2:** real tools through SDK/stdio, existing index and local provider;
  invalid/unknown ID/missing index, MCP↔HTTP TCP in both directions with AI_BUSY;
  stdout protocol and private stderr, resources closed. Evidence in PROGRESS 30.
- **07.3:** example/configuration checked against current official sources,
  paths and schemas verified; SDK test of the **exact command of the example** from
  another cwd, initialization/tool listing and document listing without inference.
- **VS Code/Copilot host: NOT run nor certified.** A Windows `Code.exe` was detected
  and installation metadata for 1.142.0, plus a `copilot` command in WSL.
  This does not verify an operable WSL/Copilot session, account/policies nor tools
  called in that host. No UI was opened, nothing was authenticated, installed nor personal
  configuration written. A limit of this run's environment; do not claim the binary is missing.
  The SDK test remains valid, but does not replace completing the manual steps.

It does not guarantee compatibility with all hosts/versions. The host controls its
model, provider, telemetry, history and sending of fragments: **a local Docvernia does not
make the Copilot host local**. Review its policy before giving it private documents.
Valid IDs do not prove entailment nor eliminate injection/hallucinations; the two behavioral
FAILs of 04.4 remain documented. The demo corpus contains answers to some
questions; it is not an independent quality evaluation.

## Official sources (consulted 2026-11-14)

- [Connecting servers in VS Code](https://code.visualstudio.com/docs/copilot/customization/mcp-servers): Command(stdio), Session Target/Copilot, controls and real-call verification.
- [Current MCP reference](https://code.visualstudio.com/docs/agents/reference/mcp-configuration): `mcpServers`, personal/remote configuration, `cwd/env/tools` fields, incompatibility of the old `servers` format.
- [Management and remote environments](https://code.visualstudio.com/docs/agents/run/manage-mcp-servers): execution on the harness host, personal configuration not forwarded, Show Output and restart.
- [VS Code and WSL](https://code.visualstudio.com/docs/remote/wsl): WSL remote window and environment; not equivalent to running Linux commands directly on Windows.

This guide does not write `.mcp.json`, `.vscode/mcp.json` nor global configuration files.
The JSON is a **documentation example**, not an automatic activation.
