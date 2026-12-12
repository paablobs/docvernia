#!/usr/bin/env bash
# Project checks; they neither require Ollama nor download models.
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
export UV_PYTHON_DOWNLOADS=never
uv run --locked --project backend ruff check backend
uv run --locked --project backend ruff format --check backend
uv run --locked --project backend pytest backend/tests
uv run --locked --project backend python scripts/test_verify_clean.py
npm --prefix frontend run lint
npm --prefix frontend test
npm --prefix frontend run build
