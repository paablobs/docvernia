"""Official SDK subprocess stdio, actual Chroma/catalog/search and cross-process locks."""

import asyncio
import json
import subprocess
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from test_search import indexed as indexed

from docvernia.chunking import chunk_document
from docvernia.config import Settings
from docvernia.generations import ai_lock, index_lock

HELPER = Path(__file__).with_name("mcp_process.py")


class CheckedStream:
    """Every delivered stdout line must parse as a JSON-RPC message, never a log."""

    def __init__(self, inner, frames):
        self.inner = inner
        self.frames = frames

    async def receive(self):
        message = await self.inner.receive()
        assert not isinstance(message, Exception), repr(message)
        data = json.loads(message.message.model_dump_json(by_alias=True))
        assert data["jsonrpc"] == "2.0"
        self.frames.append(data)
        return message

    def __aiter__(self):
        return self

    async def __anext__(self):
        import anyio

        try:
            return await self.receive()
        except anyio.EndOfStream:
            raise StopAsyncIteration from None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        await self.inner.aclose()


@asynccontextmanager
async def session(settings, *, gate=False):
    frames = []
    stderr_path = settings.root_dir / "mcp-stderr.log"
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(HELPER), "mcp", str(settings.root_dir), "gate" if gate else "now"],
        cwd=str(settings.root_dir),
    )
    with stderr_path.open("w") as errlog:
        async with stdio_client(params, errlog=errlog) as (read, write):
            async with ClientSession(CheckedStream(read, frames), write) as client:
                await client.initialize()
                yield client, frames
    assert frames
    assert "SECRET_072" not in stderr_path.read_text()


async def wait_entered(root):
    deadline = time.monotonic() + 12
    while not (root / "entered").exists():
        assert time.monotonic() < deadline, "request never acquired locks and entered embedding"
        await asyncio.sleep(0.01)


def assert_locks_free(settings):
    with index_lock(settings.index_dir, exclusive=True), ai_lock(settings.index_dir):
        pass


def test_stdio_three_tools_real_sources_queries_and_restart(indexed):
    settings, _, corpus, _, _ = indexed
    before = (settings.index_dir / "ACTIVE").read_bytes()
    expected = {c.chunk_id: c for d in corpus.documents for c in chunk_document(d).chunks}

    async def scenario():
        previous = None
        for _ in range(2):
            async with session(settings) as (client, frames):
                assert {t.name for t in (await client.list_tools()).tools} == {
                    "search_docs",
                    "list_documents",
                    "get_document",
                }
                docs = await client.call_tool("list_documents", {})
                assert not docs.is_error
                summaries = docs.structured_content["documents"]
                assert {d["path"] for d in summaries} == {d.path for d in corpus.documents}
                for summary in summaries:
                    result = await client.call_tool("get_document", {"document_id": summary["id"]})
                    assert not result.is_error
                    source = next(d for d in corpus.documents if d.path == summary["path"])
                    assert result.structured_content["text"] == source.text
                result = await client.call_tool("search_docs", {"query": "Unicode 🦉", "top_k": 20})
                assert not result.is_error
                hits = result.structured_content["hits"]
                assert {h["chunk_id"] for h in hits} == set(expected)
                for hit in hits:
                    chunk = expected[hit["chunk_id"]]
                    assert hit == {k: getattr(chunk, k) for k in hit if k != "score"} | {
                        "score": pytest.approx(1.0 if chunk.path == "a.md" else 0.0)
                    }
                assert json.loads(result.content[0].text) == result.structured_content
                if previous is not None:
                    assert hits == previous
                previous = hits
                assert len(frames) >= 6
            stderr = (settings.root_dir / "mcp-stderr.log").read_text()
            assert "MCP_TEST_MARKER_072" in stderr
            assert "API_RUNTIME_EVENT" in stderr
            assert (settings.root_dir / "model_closed").exists()
            assert_locks_free(settings)

    asyncio.run(scenario())
    assert (settings.index_dir / "ACTIVE").read_bytes() == before


def test_invalid_unknown_ids_and_missing_index_are_private(indexed, tmp_path):
    settings, *_ = indexed

    async def scenario():
        async with session(settings) as (client, _):
            for value, code in [
                ("../../SECRET_072", "INVALID_INPUT"),
                ("doc_" + "f" * 64, "CATALOG_NOT_FOUND"),
            ]:
                result = await client.call_tool("get_document", {"document_id": value})
                assert result.is_error
                assert result.structured_content["code"] == code
                assert "SECRET_072" not in result.model_dump_json()
        empty = settings.root_dir / "empty"
        empty.mkdir()
        missing = Settings(root_dir=empty)
        async with session(missing) as (client, _):
            for tool, args in [("list_documents", {}), ("search_docs", {"query": "query"})]:
                result = await client.call_tool(tool, args)
                assert result.is_error
                assert result.structured_content["code"] == "INDEX_MISSING"
                assert str(empty) not in result.model_dump_json()
        assert not missing.index_dir.exists()

    asyncio.run(scenario())
    assert_locks_free(settings)


@pytest.mark.parametrize("first", ["http", "mcp"])
def test_cross_process_http_mcp_busy_while_other_is_pending(indexed, first):
    settings, *_ = indexed
    before = (settings.index_dir / "ACTIVE").read_bytes()

    async def scenario():
        async with session(settings, gate=first == "mcp") as (client, _):
            process = None
            pending = None
            try:
                if first == "http":
                    process = subprocess.Popen(
                        [sys.executable, str(HELPER), "http", str(settings.root_dir), "gate"],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                    )
                else:
                    pending = asyncio.create_task(
                        client.call_tool("search_docs", {"query": "query"})
                    )
                await wait_entered(settings.root_dir)
                if first == "http":
                    busy = await client.call_tool("search_docs", {"query": "second"})
                    assert busy.is_error and busy.structured_content["code"] == "AI_BUSY"
                else:
                    result = await asyncio.to_thread(
                        subprocess.run,
                        [sys.executable, str(HELPER), "http", str(settings.root_dir), "now"],
                        capture_output=True,
                        text=True,
                        check=True,
                        timeout=12,
                    )
                    payload = json.loads(result.stdout)
                    assert payload["status"] == 409 and payload["body"]["code"] == "AI_BUSY"
                (settings.root_dir / "release").write_text("go")
                if process:
                    output, error = await asyncio.to_thread(process.communicate, timeout=12)
                    assert process.returncode == 0, error
                    assert json.loads(output)["status"] == 200
                if pending:
                    assert not (await pending).is_error
            finally:
                (settings.root_dir / "release").write_text("go")
                if pending and not pending.done():
                    await pending
                if process and process.poll() is None:
                    process.kill()
                    process.communicate(timeout=5)

    asyncio.run(scenario())
    assert (settings.index_dir / "ACTIVE").read_bytes() == before
    assert (settings.root_dir / "model_closed").exists()
    assert_locks_free(settings)
