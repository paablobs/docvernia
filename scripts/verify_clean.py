#!/usr/bin/env python3
"""Opt-in REAL clean-install verification. No models/drivers/global tools installed.

Run with Python 3.12 from a checkout. The disposable checkout is built from HEAD,
plus this exact harness; package download caches may be reused, environments never.
All logs/state stay in a new temporary directory (printed for inspection).
"""

import argparse
import asyncio
import hashlib
import http.client
import json
import math
import os
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

QUESTION = "What Python and SQLite does Brisal 0.4 need?"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def now():
    return datetime.now(UTC).isoformat()


def save(path, value):
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    temporary.replace(path)


TERMINATE_SECONDS = 30


def signal_group(process, signum):
    try:
        os.killpg(process.pid, signum)
    except ProcessLookupError:
        return False
    return True


def group_ended(process, seconds):
    deadline = time.monotonic() + seconds
    while True:
        process.poll()  # Reap the leader; a zombie keeps its group alive.
        if not signal_group(process, 0):
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.05)


def stop(process):
    """End the whole process group: a descendant can outlive its leader."""
    if signal_group(process, signal.SIGTERM) and not group_ended(
        process, TERMINATE_SECONDS
    ):
        signal_group(process, signal.SIGKILL)
        group_ended(process, 10)
    process.wait(timeout=10)


def execute(command, root, env, log, timeout):
    started = time.monotonic()
    with log.open("wb") as stream:
        process = subprocess.Popen(
            command,
            cwd=root,
            env=env,
            stdout=stream,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            code = process.wait(timeout=timeout)
        finally:
            stop(process)
    require(code == 0, f"command failed ({code}); inspect local log {log.name}")
    return round(time.monotonic() - started, 3)


def require_port_free(port=8000):
    with socket.socket() as probe_socket:
        probe_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe_socket.bind(("127.0.0.1", port))


class RejectRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def local_opener():
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}), RejectRedirect()
    )


def fetch(path, body=None, checkpoint=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        "http://127.0.0.1:8000" + path,
        data=data,
        headers={} if body is None else {"Content-Type": "application/json"},
    )
    try:
        response = local_opener().open(
            request,
            timeout=600,
        )
    except urllib.error.HTTPError as error:
        response = error
    except OSError as error:
        if checkpoint:
            save(checkpoint, {"http_status": None, "error_type": type(error).__name__})
        raise
    with response:
        limit = 4 * 1024 * 1024
        try:
            raw = response.read(limit + 1)
        except (OSError, http.client.HTTPException) as error:
            if checkpoint:
                save(
                    checkpoint,
                    {
                        "http_status": response.status,
                        "error_type": type(error).__name__,
                        "body_read_incomplete": True,
                    },
                )
            raise
        if checkpoint:
            # Persist BEFORE decoding/DTO/status checks or any restart/MCP operation.
            save(
                checkpoint,
                {
                    "http_status": response.status,
                    "body_utf8": raw.decode("utf-8", errors="replace"),
                    "oversized": len(raw) > limit,
                },
            )
        require(response.status == 200, "HTTP status not 200; see retained checkpoint")
        require(len(raw) <= limit, "HTTP response too large")
        return json.loads(raw)


def probe(root, logs):
    """Runs ONLY in the fresh venv, after the fresh index CLI has exited."""
    import docvernia
    from docvernia.chunking import chunk_document
    from docvernia.config import load_settings
    from docvernia.corpus import read_corpus
    from docvernia.http_contracts import AnswerResponse, SearchResponse
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    settings = load_settings()
    require(
        Path(docvernia.__file__).resolve().is_relative_to(root),
        "import outside fresh checkout",
    )
    require(settings.root_dir == root, "wrong checkout")
    require(settings.docs_dir == root / "examples/docs", "wrong corpus")
    require(settings.index_dir == root / "data/index", "wrong index")
    corpus = read_corpus(settings)
    chunks = {c.chunk_id: c for d in corpus.documents for c in chunk_document(d).chunks}
    active_path = root / "data/index/ACTIVE"
    active_bytes = active_path.read_bytes()
    active = json.loads(active_bytes)
    require(active["chunks"] == len(chunks) == 41, "unexpected chunk count")

    def check_hits(hits):
        require(bool(hits), "no hits")
        for hit in hits:
            chunk = chunks[hit["chunk_id"]]
            require(
                all(hit[k] == getattr(chunk, k) for k in hit if k != "score"),
                "citation metadata/text mismatch",
            )
            require(math.isfinite(hit["score"]), "nonfinite score")

    persisted_document = {}

    def api_cycle(first):
        # Do not attach to or terminate any pre-existing listener.
        require_port_free()
        with (logs / ("api-first.log" if first else "api-restart.log")).open(
            "wb"
        ) as stream:
            process = subprocess.Popen(
                [sys.executable, "-m", "docvernia", "api"],
                cwd=root,
                env=os.environ.copy(),
                stdout=stream,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            try:
                deadline = time.monotonic() + 60
                while True:
                    require(process.poll() is None, "API exited before health")
                    try:
                        require(fetch("/health") == {"status": "ok"}, "invalid health")
                        break
                    except OSError:
                        require(time.monotonic() < deadline, "API startup timeout")
                        time.sleep(0.2)
                status = fetch("/status")
                require(
                    status["index"]["state"] == "catalog_validated", "invalid status"
                )
                documents = fetch("/documents")["documents"]
                selected = next(
                    d for d in documents if d["path"] == "01-installation.md"
                )
                document = fetch("/documents/" + selected["id"])
                if first:
                    persisted_document.update(document)
                    answer = fetch(
                        "/ask", {"query": QUESTION}, logs.parent / "ask-checkpoint.json"
                    )
                    AnswerResponse.model_validate_json(json.dumps(answer))
                    require(answer["status"] == "answered", "ask did not answer")
                    check_hits(answer["sources"])
                    return answer, process.pid
                require(
                    document == persisted_document, "document changed across restart"
                )
                hits = fetch("/search", {"query": QUESTION})
                SearchResponse.model_validate_json(json.dumps(hits))
                check_hits(hits["hits"])
                return {"status": status, "search": hits}, process.pid
            finally:
                stop(process)

    answer, first_pid = api_cycle(True)
    require(active_path.read_bytes() == active_bytes, "ACTIVE changed after ask")
    restarted, second_pid = api_cycle(False)
    require(first_pid != second_pid, "API was not restarted")

    async def mcp_check():
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "docvernia", "mcp"],
            cwd=str(root),
            env=os.environ.copy(),
        )
        with (logs / "mcp.log").open("w") as errlog:
            async with (
                stdio_client(params, errlog=errlog) as (read, write),
                ClientSession(read, write) as client,
            ):
                await client.initialize()
                tools = sorted(t.name for t in (await client.list_tools()).tools)
                require(
                    tools == ["get_document", "list_documents", "search_docs"],
                    "wrong MCP tools",
                )

                async def call(name, arguments):
                    result = await client.call_tool(name, arguments)
                    require(not result.is_error, "MCP tool failed: " + name)
                    return result.structured_content

                listed = await call("list_documents", {})
                require(
                    {d["path"] for d in listed["documents"]}
                    == {d.path for d in corpus.documents},
                    "wrong MCP corpus",
                )
                doc = next(
                    d for d in listed["documents"] if d["path"] == "01-installation.md"
                )
                fetched = await call("get_document", {"document_id": doc["id"]})
                original = next(d for d in corpus.documents if d.path == doc["path"])
                require(fetched["text"] == original.text, "MCP document mismatch")
                hits = await call("search_docs", {"query": QUESTION})
                SearchResponse.model_validate_json(json.dumps(hits))
                check_hits(hits["hits"])
                return {
                    "tools": tools,
                    "documents": len(listed["documents"]),
                    "document": fetched,
                    "search": hits,
                }

    mcp = asyncio.run(asyncio.wait_for(mcp_check(), timeout=600))
    require(active_path.read_bytes() == active_bytes, "ACTIVE changed on restart/MCP")
    require(
        len(list((root / "data/index/generations").iterdir())) == 1,
        "unexpected generations",
    )
    return {
        "active": active,
        "ask": answer,
        "api_restart": restarted,
        "different_api_processes": True,
        "persisted_document": persisted_document,
        "mcp": mcp,
        "active_unchanged_after_ask_restart_mcp": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run", action="store_true", help="Opt in to real indexing/inference"
    )
    parser.add_argument("--probe", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    require(sys.version_info[:2] == (3, 12), "Python3.12 required")
    require(not sys.flags.optimize, "do not run optimized")
    os.umask(0o077)

    def terminated(_signal, _frame):
        raise SystemExit(143)

    signal.signal(signal.SIGTERM, terminated)
    if args.probe:
        root = Path.cwd().resolve()
        result = probe(root, root.parent / "logs")
        save(root.parent / "probe.json", result)
        return
    if not args.run:
        parser.error("requires --run; performs real local indexing and generation")
    source = Path(__file__).resolve().parent.parent
    require(
        Path(
            subprocess.check_output(
                ["git", "rev-parse", "--show-toplevel"], cwd=source, text=True
            ).strip()
        )
        == source,
        "not repo root",
    )
    for binary in ("git", "uv", "npm", "node", "python3.12"):
        require(shutil.which(binary), "missing prerequisite: " + binary)
    workspace = Path(tempfile.mkdtemp(prefix="docvernia-clean-"))
    root = workspace / "checkout"
    root.mkdir()
    logs = workspace / "logs"
    logs.mkdir()
    home = workspace / "home"
    home.mkdir()
    for config in ("npm-user.conf", "npm-global.conf"):
        (home / config).touch()
    print(f"Workspace/logs (retained, private): {workspace}", flush=True)
    # No inherited application settings, proxy credentials, .npmrc or uv config.
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(home),
        "LANG": "C.UTF-8",
        "UV_NO_CONFIG": "1",
        "UV_PYTHON_DOWNLOADS": "never",
        "UV_CACHE_DIR": str(Path.home() / ".cache/uv"),
        "npm_config_cache": str(Path.home() / ".npm"),
        "npm_config_userconfig": str(home / "npm-user.conf"),
        "npm_config_globalconfig": str(home / "npm-global.conf"),
        "DOCVERNIA_ROOT": str(root),
        "NO_COLOR": "1",
    }
    report = {
        "schema_version": 1,
        "status": "running",
        "started_at": now(),
        "source_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=source, text=True
        ).strip(),
        "harness_sha256": sha(Path(__file__)),
        "phases": {},
        "limits": [
            "existing host toolchain and Ollama models required",
            "package caches allowed; new venv/node_modules/index/HOME",
            "not an OS/container sandbox or GPU/interactive-host/remote-CI certification",
            "one public known question; not a new evaluation or factual-quality guarantee",
        ],
    }
    save(workspace / "report.json", report)
    try:
        archive = workspace / "source.tar"
        with archive.open("wb") as stream:
            subprocess.run(
                ["git", "archive", report["source_commit"]],
                cwd=source,
                stdout=stream,
                check=True,
            )
        with tarfile.open(archive) as bundle:
            bundle.extractall(root, filter="data")
        shutil.copyfile(__file__, root / "scripts/verify_clean.py")
        for p in (
            ".env",
            "backend/.venv",
            "frontend/node_modules",
            "data/index/ACTIVE",
        ):
            require(not (root / p).exists(), "not a clean archive: " + p)
        require(
            not (root / "data/index").exists()
            or not any((root / "data/index").iterdir()),
            "index directory not empty",
        )
        require(
            all(
                not p.is_symlink() or p.resolve().is_relative_to(root)
                for p in root.rglob("*")
            ),
            "escaping symlink",
        )
        baseline = {
            str(p.relative_to(root)): sha(p) for p in root.rglob("*") if p.is_file()
        }
        report["overlay"] = {"scripts/verify_clean.py": report["harness_sha256"]}
        report["clean_initial_state"] = True
        report["lock_sha256"] = {
            p: baseline[p] for p in ("backend/uv.lock", "frontend/package-lock.json")
        }
        report["tool_versions"] = {
            tool: subprocess.check_output(command, env=env, text=True).strip()
            for tool, command in {
                "python": ["python3.12", "--version"],
                "uv": ["uv", "--version"],
                "node": ["node", "--version"],
                "npm": ["npm", "--version"],
            }.items()
        }
        commands = [
            (
                "install_backend",
                [
                    "uv",
                    "sync",
                    "--locked",
                    "--project",
                    "backend",
                    "--python",
                    "python3.12",
                ],
                900,
            ),
            (
                "install_frontend",
                [
                    "npm",
                    "--prefix",
                    "frontend",
                    "ci",
                    "--ignore-scripts",
                    "--no-audit",
                    "--no-fund",
                ],
                900,
            ),
            ("doctor", ["backend/.venv/bin/python", "-m", "docvernia", "doctor"], 60),
            ("index", ["backend/.venv/bin/python", "-m", "docvernia", "index"], 5400),
            (
                "ask_restart_mcp",
                ["backend/.venv/bin/python", "scripts/verify_clean.py", "--probe"],
                1800,
            ),
            ("checks", ["bash", "scripts/check.sh"], 900),
        ]

        def models():
            opener = local_opener()

            def get(endpoint):
                with opener.open(
                    "http://127.0.0.1:11434/api/" + endpoint, timeout=20
                ) as response:
                    return json.load(response)

            tags = get("tags")["models"]
            selected = {
                m["name"]: m["digest"]
                for m in tags
                if m["name"] in {"qwen3:4b", "embeddinggemma:latest"}
            }
            require(len(selected) == 2, "required existing model tags missing")
            return {"version": get("version")["version"], "digests": selected}

        report["models_before"] = models()
        for name, command, timeout in commands:
            report["current_phase"] = name
            save(workspace / "report.json", report)
            print(f"{now()} START {name}", flush=True)
            phase_env = dict(env)
            if name == "checks":
                phase_env["UV_OFFLINE"] = "true"
            seconds = execute(command, root, phase_env, logs / (name + ".log"), timeout)
            if name == "index":
                lines = (logs / "index.log").read_text().splitlines()
                report["index"] = json.loads(lines[-1])
                require(
                    report["index"]["status"] == "ok"
                    and report["index"]["files"] == 10
                    and report["index"]["chunks"] == 41
                    and report["index"]["errors"] == 0,
                    "unexpected index report",
                )
            report["phases"][name] = {"status": "passed", "seconds": seconds}
            save(workspace / "report.json", report)
            print(f"{now()} PASS {name} ({seconds}s)", flush=True)
        report["probe"] = json.loads((workspace / "probe.json").read_text())
        require(
            all(
                (root / p).is_file() and sha(root / p) == digest
                for p, digest in baseline.items()
            ),
            "tracked input changed",
        )
        require(not (root / ".env").exists(), "unexpected dotenv")
        report["models_after"] = models()
        require(
            report["models_after"] == report["models_before"], "model identity changed"
        )
        report["all_archived_files_unchanged"] = True
        report["status"] = "passed"
    except BaseException:
        report["status"] = "failed"
        raise
    finally:
        report["finished_at"] = now()
        save(workspace / "report.json", report)


if __name__ == "__main__":
    main()
