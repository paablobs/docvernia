# Automatic checks — 09.1

The [checks.yml](../.github/workflows/checks.yml) workflow runs one job on
`ubuntu-24.04` on every `push`, `pull_request` or manual `workflow_dispatch` run.
It does not publish, deploy or generate indexes. There are no path filters:
changes to the corpus, configuration and tests also run the checks.

## Local and CI contract

[scripts/check.sh](../scripts/check.sh) is reused, without duplicating its checks:

1. `ruff check backend` and `ruff format --check backend`.
2. `pytest backend/tests`: fixtures, temporary Chroma with synthetic vectors and
   simulated transports; external connections are blocked in the tests. It includes
   the MCP integration over stdio, not an Ollama server.
3. `scripts/test_verify_clean.py`: model-free unit tests of the clean-install harness.
4. ESLint and Node tests for the frontend.
5. `npm run build`: first `npm run typecheck` (TypeScript without emit) and then
   the Vite build. It does not need a running backend.

Versions: Python `3.12` read from `backend/.python-version` (the exact patch
may vary), uv `0.13.6` and Node `24.11.1`. Packages are installed from
`backend/uv.lock` and `frontend/package-lock.json`; the locks are not updated.
With those runtimes already available, from the project root:

```bash
UV_PYTHON_DOWNLOADS=never uv sync --locked --project backend --python python3.12
npm --prefix frontend ci --ignore-scripts --no-audit --no-fund
UV_OFFLINE=true ./scripts/check.sh
```

Installation needs Internet for uncached dependencies. The offline flag applies only
to uv during the checks; it does **not** turn the whole runner into a network-free
sandbox. No npm lifecycle scripts run on install; `npm run build` does explicitly run
the project build. No global packages are installed in the developer's environment.

## Security and limits

- Actions pinned to a full SHA (reference tag in comments); when updating
  them, check provenance and inputs, do not replace with `@main`.
- Only `contents: read`, no configured secrets or provider keys.
  GitHub supplies its ephemeral read token for the private-repository
  checkout/setup; `persist-credentials: false` avoids leaving it available to the
  check commands. There is no need to create a PAT.
- It does not use `pull_request_target`, `workflow_run`, self-hosted runners, Actions
  dependency caches, services, submodules or artifact uploads.
- 20-minute timeout; a new run for the same ref cancels the previous one.
- It does not install/run Ollama, drivers, models, real evaluations or GPU smoke
  tests. It does not read `.env` or private indexes from a development machine in the
  clean CI checkout. Fixtures are not equivalent to validating RAG semantic quality.
- It does not include the optional browser tests that need Chromium, nor claim
  compatibility with every Python/Node patch version or operating system.

## Evidence and state

The commands above and the local validations are recorded in
[PROGRESS.md](../PROGRESS.md). A successful local run does **not** prove that
GitHub ran the workflow. On closing 09.1, remote CI remains **NOT
OBSERVED**: no push was made and `workflow_dispatch` was not run. The 09.2 task for
README/architecture and the 09.4 clean RAG installation are not part of 09.1.

Official references consulted for the action pins and inputs:
[checkout](https://github.com/actions/checkout),
[setup-python](https://github.com/actions/setup-python),
[setup-node](https://github.com/actions/setup-node) and
[setup-uv](https://github.com/astral-sh/setup-uv).
