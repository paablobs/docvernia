# Docvernia demo — 60–90 second script

A demo over **public fictitious documentation**, not a customer's: the ten Markdown
files [about Brisal](../examples/docs/00-overview.md) are already included in the repository.
Brisal is not a program that needs to be installed. The chosen questions are
public/known; this is not a blind evaluation nor does it replace
[the results and failures of 08.4](../evals/final-results.md). The corpus, the questions
and the model's answers are in English. (The first version of this record, run on the Spanish
corpus, is kept as [frozen/demo-evidence-es.json](../evals/frozen/demo-evidence-es.json).)

## Evidence obtained, with no staged results

[Real record of this demo](demo/evidence.json), 2026-11-15
23:15:23–23:17:10 UTC, run on an **uncommitted working tree** on top of `f830f89` that held the
English corpus (corpus fingerprint `e85f5975…`, index `gen_cae595a1…`, 10 documents / 84 chunks);
that corpus was committed afterwards in `d1a6a88`, so the record names `f830f89` as its base commit:

| Step run once | Observed result |
| --- | --- |
| `POST /ask`: What Python and SQLite does Brisal 0.4 need? | HTTP 200, `answered`: "Brisal 0.4 requires Python 3.12 and SQLite 3.35 or later." 60.351 s wall clock; backend `elapsed_ms=58085`. |
| Source actually cited | `09-demo-questions.md`, section "Answerable questions", lines 8–12. Exact text and IDs in the record. It is not replaced by a more eye-catching source. |
| `POST /ask`: How much does the Brisal enterprise plan cost? | HTTP 200, `insufficient_evidence`, "I could not find enough information in the indexed documentation", no sources. 41.744 s wall clock. |
| Official MCP SDK over stdio | `list_tools`: the three tools; `list_documents`: ten documents; `get_document` with the returned ID of `01-installation.md`, text equal to the original Markdown. |

Ollama 0.40.13, `qwen3:4b` and `embeddinggemma:latest` existing; digests and ACTIVE
pointer before/after in the record. There were no downloads, parameter changes,
reindexing, fixtures, new reserved questions nor tuning to improve this
output. It is a **one-off demo**, not proof of general quality. Both timings
include real communication; the HTTP wall-clock time is not equal to `elapsed_ms`.

### UI image

[`ui.png`](demo/ui.png) was added on 2027-01-01. It is the real UI, in Chromium, showing the
"supported" answer of [the record](demo/evidence.json): question, answer, source, models and
`elapsed_ms` are the recorded ones. The API was replaced by that record and no model was run, so it
is **not** evidence that the browser was connected during the demo. The environment status was not
recorded and is left out of the image. [`capture.mjs`](demo/capture.mjs) draws it again.

### UI screenshots: not available in the original run

During the original 09.3 run (Spanish corpus), the real UI was built and the preview responded GET 200. The UI capture was not retried for the English re-run. An existing Chromium connected
over CDP and evaluated `1+1`, but `Page.navigate` timed out before loading the page.
`/ask` was not run from the browser in those attempts. **No invented screenshots
were included, nor from fixtures or a reconstructed UI**. The queries in
the table were run afterwards from an HTTP client against the real API, not
from the UI. There is also no recorded video nor a certified interactive assistant host:
the script below is material prepared for presenting/recording.

The cleanup of the temporary harness was fixed only in `/tmp` after detecting an
indefinite wait caused by processes terminated by a signal; the versioned helper
and the product were not changed. The own API/preview/Chromium processes were
closed. If a screenshot is obtained later, add provenance/date and
real state, without presenting it retroactively as evidence of this run.

## Preparation off camera

Follow [installation, configuration and index](../README.md) and
[the MCP connection](mcp-connection.md). Use the included fictitious corpus and the
already compatible index; do not rebuild it just to record. Do not open private data.
Check that ports are free; run from the checkout root:

```bash
# API terminal; leave open during the two queries.
uv run --locked --offline --project backend python -m docvernia api
```

If the UI can be opened in the presenter's browser, use **the real product**:

```bash
npm --prefix frontend run build
npm --prefix frontend run preview -- --host 127.0.0.1 --port 4173
```

Open `http://127.0.0.1:4173/` (not `localhost` as a substitute for Origin). Otherwise,
present the terminal/API, as in the evidence obtained. Do not mock the UI to make up
for a failed screenshot. Do not show terminals with secrets, private variables or
personal host configurations.

## Proposed script: 90 seconds, no latency promise

| Target time | Action / voice |
| --- | --- |
| 00–05 | "Docvernia queries local documentation. These ten files are made up; they do not come from a customer." Show the corpus or the project name, not private configuration. |
| 05–42 | Send the supported query. "It retrieves fragments and generates with local Ollama." Keep the real wait visible. When it finishes, show the answer and source: Python 3.12 / SQLite >= 3.35, lines 8–12. If the UI works, expand the source; with a terminal, show the `sources` object as is. |
| 42–77 | Ask about the enterprise price. "The corpus does not document prices." Show the real abstention, without inventing a rate or replacing an incorrect answer. |
| 77–85 | Show `list_documents` / `get_document` from MCP: "Another host can read the same corpus through tools; MCP is not RAG and does not generate this answer." For this demo the stdio SDK was used, not a certified assistant. |
| 85–90 | "A valid citation does not guarantee truth. There are known failures and model terms separate from MIT." Show links to the evaluation and licenses. |

The two observed POSTs added up to **102.095 s wall clock**, plus startup/MCP/narration.
Duration depends on the machine/load/model: if it exceeds 90 s, use a wait cut
**explicitly labeled**, or present a replay of the record
marked **"recorded run, not live"**. Do not silently speed up nor
promise that any machine will finish in 90 s. There is no guarantee of repeating the
same answers. On a failure/error/hallucination, show it and stop; do not ask again
until getting a nice result nor change the corpus/prompt.

## Presentation queries (real operation, opt-in)

With the API already started, each following command performs real inference once.
It is not necessary to repeat them to read/verify the included record:

```bash
curl --noproxy '*' --fail-with-body --silent --show-error \
  http://127.0.0.1:8000/ask -H 'Content-Type: application/json' \
  --data '{"query":"What Python and SQLite does Brisal 0.4 need?"}'

curl --noproxy '*' --fail-with-body --silent --show-error \
  http://127.0.0.1:8000/ask -H 'Content-Type: application/json' \
  --data '{"query":"How much does the Brisal enterprise plan cost?"}'
```

The price is not anywhere in the corpus; a one-off abstention does not erase the 2/3
negative abstention nor the false claims of the final evaluation. This demo's citation
comes from a table of example answers; it is not a neutral benchmark.
The fictitious installation retrieved via MCP offers another documentary reading,
but it is not passed off as the source chosen by the model.

## MCP tools, real SDK client without an external assistant

This example reproduces the same transport and calls observed, without an LLM,
recursive HTTP or any need to open an editor/host with credentials. It uses the ID
returned by the server; it does not build one by hand. It requires the compatible index:

```bash
uv run --locked --offline --project backend python - <<'PY'
import asyncio
import json
import os
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    root = Path.cwd().resolve()
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "docvernia", "mcp"], cwd=str(root),
        env={**os.environ, "DOCVERNIA_ROOT": str(root)},
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as client:
            await client.initialize()
            listed = await client.call_tool("list_documents", {})
            if listed.is_error:
                raise RuntimeError("list_documents failed")
            print(json.dumps(listed.structured_content, ensure_ascii=False))
            doc = next(d for d in listed.structured_content["documents"]
                       if d["path"] == "01-installation.md")
            fetched = await client.call_tool("get_document", {"document_id": doc["id"]})
            if fetched.is_error:
                raise RuntimeError("get_document failed")
            print(json.dumps(fetched.structured_content, ensure_ascii=False))

asyncio.run(main())
PY
```

For an interactive host follow the [MCP guide](mcp-connection.md): it may transmit
content to that host's provider. This task does not claim to have tested that human
integration. Stop with Ctrl+C the processes started for presenting;
do not stop or reconfigure someone else's Ollama.

## License and publication limits

[MIT](../LICENSE) for the own code/documentation;
[separate attributions, texts and terms](../THIRD_PARTY_NOTICES.md) for
third parties/models. **No weights are distributed.** EmbeddingGemma is subject to the
Gemma Terms of Use and its policy, including conditions for hosted services;
MIT does not remove those obligations. API/UI remain loopback only, no auth,
not a service ready for the Internet. This demo does not verify clean installation 09.4,
remote CI, GPU nor universal security.
