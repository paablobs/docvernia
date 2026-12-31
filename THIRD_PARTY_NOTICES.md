# Third-party licenses and attributions

[Docvernia's MIT](LICENSE) covers the own code and documentation,
including the fictitious corpus written for this project. It **does not relicense**
dependencies, tools, models or their weights. Third-party holders and notices are
kept in the license copies linked below; they do not imply endorsement. This
repository does not distribute weights, installed environments or bundles.

## Direct dependencies

Inventory checked on **2026-11-15** against
[backend/pyproject.toml](backend/pyproject.toml),
[frontend/package.json](frontend/package.json), their locks and the installed `METADATA` /
`package.json`. Versions are those observed, not license ranges.
**[Full texts and original notices](docs/licenses/dependencies.txt)**:
28 files copied from the distributions, with provenance path and SHA-256 per
block; notices for components that their authors included there are also kept.
The compilation's header/separators are not part of those licenses.

| Python package | Version | Use | Declared main license |
| --- | --- | --- | --- |
| fastapi | 0.162.0 | runtime | MIT |
| pydantic | 2.14.2 | runtime | MIT |
| pydantic-settings | 2.16.2 | runtime | MIT |
| httpx | 0.28.1 | runtime | BSD-3-Clause |
| uvicorn | 0.54.0 | runtime | BSD-3-Clause |
| llama-index-core | 0.14.25 | runtime | MIT |
| llama-index-llms-ollama | 0.11.0 | runtime | MIT |
| llama-index-embeddings-ollama | 0.10.0 | runtime | MIT |
| llama-index-vector-stores-chroma | 0.6.0 | runtime | MIT |
| chromadb | 1.5.9 | runtime | Apache-2.0 (LICENSE text verified) |
| mcp | 2.3.0 | runtime | MIT |
| pytest | 9.2.0 | development | MIT |
| ruff | 0.17.3 | development | MIT |

Distribution sources: [PyPI](https://pypi.org/), versions/digests in
[backend/uv.lock](backend/uv.lock); the exact copyrights are in each block and
are not replaced by Docvernia's copyright.

| Frontend package | Installed version | Use | Declared main license |
| --- | --- | --- | --- |
| react | 19.3.1 | runtime | MIT |
| react-dom | 19.3.1 | runtime | MIT |
| react-markdown | 10.1.0 | runtime | MIT |
| @eslint/js | 10.0.1 | development | MIT |
| @types/node | 24.19.2 | development | MIT |
| @types/react | 19.3.0 | development | MIT |
| @types/react-dom | 19.3.0 | development | MIT |
| @vitejs/plugin-react | 6.1.2 | development | MIT |
| eslint | 10.14.0 | development | MIT |
| eslint-plugin-react-hooks | 7.1.1 | development | MIT |
| eslint-plugin-react-refresh | 0.5.7 | development | MIT |
| globals | 17.14.0 | development | MIT |
| typescript | 6.0.3 | development | Apache-2.0 |
| typescript-eslint | 8.72.1 | development | MIT |
| vite | 8.3.5 | development | MIT |

Distribution sources: [npm](https://www.npmjs.com/), versions/integrity in
[frontend/package-lock.json](frontend/package-lock.json). Vite's file, for
example, includes additional notices: **MIT in the table does not mean that all
its components are MIT**.

### Scope and redistribution

This is not an exhaustive inventory nor a legal audit of all transitive dependencies,
native binaries, tools or future versions. The locks pin packages; they do not by
themselves vouch for license compliance. No sources of those dependencies were copied
into the own code.

When installing, keep the `LICENSE`, `NOTICE` and copyrights supplied in
`backend/.venv/lib/python3.12/site-packages/` and `frontend/node_modules/`.
**Before distributing a bundle, image or executable**, also inventory all
the transitive dependencies/components actually included and attach their applicable
notices/texts; this compilation of direct dependencies does not replace that work. Do
not remove third-party notices when minifying/packaging. Ollama, Python, Node, uv and
Chromium are external tools, not components relicensed or redistributed here;
consult their respective distributions/licenses.

## Models: independent terms

`/api/show` and `/api/tags` of the existing local installation were queried,
without downloading or changing models. [Copies of the local `license` fields](docs/licenses/models.txt)
keep their texts and hashes, **not weights**. Tags can change:
record/review the digest and terms of the version used; do not infer a license from
the family name.

| Observed model | Holder/provider | Terms | Observed digest |
| --- | --- | --- | --- |
| qwen3:4b | Alibaba Cloud / Qwen team | Apache License 2.0 | `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7` |
| embeddinggemma:latest | Google | Gemma Terms of Use + Gemma Prohibited Use Policy; **not MIT nor Apache-2.0** | `85462619ee721b466c5927d109d4cb765861907d5417b9109caebc4e614679f1` |

Optional models added on 2026-12-30. Terms are those declared in the GGUF metadata
(`general.license`); neither has a local `license` text to copy, and the authors' pages were not
consulted for this entry.

| Observed model | Holder/provider | Declared terms | Observed digest |
| --- | --- | --- | --- |
| hf.co/unsloth/Qwen3.5-9B-GGUF:Q4_K_M | Qwen team; GGUF by Unsloth | [Apache-2.0](https://huggingface.co/Qwen/Qwen3.5-9B/blob/main/LICENSE) | `0c8756d182362a618011b3c184b853909f9a4cac31f0eaf27700dbf1b345d5ca` |
| embeddinggemma-2:270m | Google | Apache-2.0 | `c21dd30c1e38444d3b4faa091407b6fa97221447b4965d74931d43d7f09bbbfd` |

`backend/tests/fixtures/llm/qwen35_template.txt` is the unmodified chat template from that Qwen GGUF.

Official sources consulted on 2026-11-15:

- [Qwen3-4B: the author's LICENSE](https://huggingface.co/Qwen/Qwen3-4B/blob/main/LICENSE),
  [qwen3:4b distribution on Ollama](https://ollama.com/library/qwen3:4b).
  The local copy keeps `Copyright 2024 Alibaba Cloud` and Apache-2.0.
- [EmbeddingGemma on Ollama](https://ollama.com/library/embeddinggemma),
  [Gemma Terms of Use](https://ai.google.dev/gemma/terms),
  [Gemma Prohibited Use Policy](https://ai.google.dev/gemma/prohibited_use_policy).
  The web appendix includes EmbeddingGemma; do not confuse it with the terms of other
  families, for example Gemma 4.

**Observed date difference:** the local EmbeddingGemma field says
`Last modified: March 24, 2025`; the official page consulted says
`Last modified: April 1, 2026`. The local copy is kept unaltered, but it is not
presented as a copy of the current page nor does this document decide which version
governs each use. Review the applicable terms and their policy before using/distributing;
the links and summaries do not replace the agreement.

The Gemma terms impose usage restrictions and distribution conditions;
their definition of distribution includes offering functionality as a hosted service.
Avoiding copying weights is not enough to ignore them. Review especially §§3.1–3.2:
notices, a copy of the agreement, restrictions required of recipients and modifications,
as applicable. Notice required for non-hosted distributions:

> Gemma is provided under and subject to the Gemma Terms of Use found at ai.google.dev/gemma/terms

This code repository does not distribute Gemma nor model derivatives, does not
configure a public service and does not ensure that a future hosted publication
complies with those terms. Model outputs are not guarantees of accuracy
nor authorizations to use third-party data. Third-party data/captures incorporated in
the future require reviewing permissions separately.
