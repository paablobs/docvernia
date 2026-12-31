"""Real temporary Chroma + pinned SDK/integration via MockTransport; no sockets."""

import asyncio
import hashlib
import json
from dataclasses import FrozenInstanceError, replace
from pathlib import Path

import httpx
import pytest
from test_search import indexed as indexed

from docvernia import answer, cli, local_models
from docvernia.answer import (
    GENERATION_INSTRUCTIONS,
    QWEN35_TEMPLATE_SHA256,
    QWEN_TEMPLATE_SHA256,
    RETRY_INSTRUCTION,
    AnswerError,
    AnswerService,
)
from docvernia.context import ContextError, build_context
from docvernia.generations import ai_lock, index_lock
from docvernia.search import SearchService

TEMPLATE = (Path(__file__).parent / "fixtures/llm/qwen_template.txt").read_text()
TEMPLATE_35 = (Path(__file__).parent / "fixtures/llm/qwen35_template.txt").read_text()
TOKENIZER_35 = {"tokenizer.ggml.model": "gpt2", "tokenizer.ggml.pre": "qwen35"}


@pytest.fixture
def llm_http(monkeypatch):
    original_client, original_async = local_models.Client, local_models.AsyncClient
    state = {
        "requests": [],
        "chats": [],
        "clients": [],
        "async": [],
        "closed": [],
        "reply": None,
        "change_profile": False,
        "show_override": {},
        "metadata_error": None,
        "tags_override": None,
    }

    def handler(request):
        state["requests"].append(request)
        assert "authorization" not in request.headers
        assert "proxy-authorization" not in request.headers
        if request.url.path == "/api/tags":
            if state["metadata_error"]:
                raise state["metadata_error"]
            if state["tags_override"] is not None:
                return httpx.Response(200, json=state["tags_override"])
            return httpx.Response(
                200,
                json={
                    "models": [
                        {
                            "name": "qwen3:4b",
                            "model": "qwen3:4b",
                            "digest": ("b" if state["change_profile"] and state["chats"] else "a")
                            * 64,
                        }
                    ]
                },
            )
        if request.url.path == "/api/show":
            return httpx.Response(
                200,
                json={
                    "template": TEMPLATE,
                    "model_info": {
                        "tokenizer.ggml.model": "gpt2",
                        "tokenizer.ggml.pre": "qwen2",
                        "tokenizer.ggml.add_bos_token": False,
                    },
                    **state["show_override"],
                },
            )
        assert request.url.path == "/api/chat"
        sent = json.loads(request.content)
        state["chats"].append(sent)
        if state["reply"]:
            result = state["reply"](sent, len(state["chats"]))
            if isinstance(result, Exception):
                raise result
            if isinstance(result, httpx.Response):
                return result
            return httpx.Response(200, json=result)
        return httpx.Response(200, json=valid_response(sent))

    def sync_factory(**kwargs):
        client = original_client(**kwargs, transport=httpx.MockTransport(handler))
        original_close = client.close

        def close():
            state["closed"].append(client)
            original_close()

        client.close = close
        state["clients"].append(client)
        return client

    def async_factory(**kwargs):
        client = original_async(**kwargs, transport=httpx.MockTransport(handler))
        state["async"].append(client)
        return client

    monkeypatch.setattr(local_models, "Client", sync_factory)
    monkeypatch.setattr(local_models, "AsyncClient", async_factory)
    yield state
    for client in state["clients"]:
        client.close()
    for client in state["async"]:
        asyncio.run(client.close())


def valid_response(sent, content=None):
    fragments = json.loads(sent["messages"][1]["content"])["fragments"]
    return {
        "model": "qwen3:4b",
        "done": True,
        "done_reason": "stop",
        "prompt_eval_count": 300,
        "eval_count": 70,
        "message": {
            "role": "assistant",
            "content": content
            if content is not None
            else json.dumps(
                {
                    "status": "answered",
                    "answer": "Cited answer 漢字.",
                    "citations": [fragments[0]["chunk_id"]],
                }
            ),
        },
    }


def assert_unlocked(settings):
    with index_lock(settings.index_dir, exclusive=True):
        with ai_lock(settings.index_dir):
            pass


def test_answer_exact_sources_parameters_budget_cleanup_and_no_rebuild(indexed, llm_http):
    settings, _, _, _, embeddings = indexed
    before = (settings.index_dir / "ACTIVE").read_bytes()
    result = AnswerService(settings).ask("query", 4)
    assert result.status == "answered" and len(result.sources) == 1
    assert result.answer == "Cited answer 漢字."
    assert result.models_used.llm == "qwen3:4b"
    assert result.models_used.embedding == "embeddinggemma:latest"
    assert result.elapsed_ms >= 0 and embeddings[0].closed
    assert len(llm_http["chats"]) == 1 and llm_http["closed"] == llm_http["clients"]
    sent = llm_http["chats"][0]
    assert sent["model"] == "qwen3:4b" and sent["stream"] is False
    assert sent["think"] is False and sent["keep_alive"] == 0
    assert sent["format"] == answer.REPLY_FORMAT
    assert answer.REPLY_FORMAT_JSON in sent["messages"][0]["content"]
    assert sent["truncate"] is False and sent["shift"] is False
    chat_request = next(r for r in llm_http["requests"] if r.url.path == "/api/chat")
    assert int(chat_request.headers["content-length"]) == len(chat_request.content)
    assert sent["options"] == {"temperature": 0.0, "num_ctx": 4096, "num_predict": 512}
    assert not sent.get("tools")
    records = json.loads(sent["messages"][1]["content"])["fragments"]
    assert result.sources[0].chunk_id == records[0]["chunk_id"]
    assert result.sources[0].text == records[0]["text"]
    assert len(records) > len(result.sources)  # sources used != candidates
    assert GENERATION_INSTRUCTIONS in sent["messages"][0]["content"]
    assert RETRY_INSTRUCTION not in sent["messages"][0]["content"]
    assert sum(len(m["content"].encode()) for m in sent["messages"]) + 256 + 512 <= 4096
    assert (settings.index_dir / "ACTIVE").read_bytes() == before
    with pytest.raises(FrozenInstanceError):
        result.answer = "altered"
    assert_unlocked(settings)


INVALID = [
    "not JSON",
    "```json\n{}\n```",
    "{} trailing",
    "[]",
    "null",
    "{}",
    '{"status":"answered","answer":"a","citations":[]}',
    '{"status":"answered","answer":"a","citations":["chk_' + "f" * 64 + '"]}',
    '{"status":"insufficient_evidence","answer":"a","citations":["x"]}',
    '{"status":"answered","answer":3,"citations":[]}',
    '{"status":"insufficient_evidence","answer":" ","citations":[]}',
    '{"status":"insufficient_evidence","answer":"a","citations":[],"extra":1}',
    '{"status":"insufficient_evidence","status":"answered","answer":"a","citations":[]}',
    '{"status":"insufficient_evidence","answer":"a","citations":[],"x":NaN}',
    '{"status":"insufficient_evidence","answer":"\\ud800","citations":[]}',
]


@pytest.mark.parametrize("invalid", INVALID)
def test_invalid_json_status_citations_retries_once_then_safe_error(indexed, llm_http, invalid):
    settings = indexed[0]
    llm_http["reply"] = lambda sent, n: valid_response(sent, invalid)
    with pytest.raises(AnswerError) as caught:
        AnswerService(settings).ask("PRIVATE query")
    assert caught.value.code == "LLM_INVALID_RESPONSE"
    assert "PRIVATE" not in str(caught.value) and invalid not in str(caught.value)
    assert len(llm_http["chats"]) == 2
    assert llm_http["chats"][0]["messages"][1] == llm_http["chats"][1]["messages"][1]
    assert llm_http["chats"][1]["messages"][0]["content"].endswith(RETRY_INSTRUCTION)
    assert llm_http["chats"][1]["messages"][0]["content"] == (
        llm_http["chats"][0]["messages"][0]["content"] + RETRY_INSTRUCTION
    )
    assert llm_http["closed"] == llm_http["clients"]
    assert_unlocked(settings)


def test_invalid_first_then_valid_same_ids_question_and_bounded_correction(indexed, llm_http):
    llm_http["reply"] = lambda sent, n: valid_response(sent, "bad" if n == 1 else None)
    result = AnswerService(indexed[0]).ask("query")
    assert result.status == "answered" and len(llm_http["chats"]) == 2
    first, retry = llm_http["chats"]
    assert first["messages"][1] == retry["messages"][1]
    assert len(first["messages"]) == len(retry["messages"]) == 2
    for sent in (first, retry):
        assert sum(len(m["content"].encode()) for m in sent["messages"]) + 256 + 512 <= 4096


@pytest.mark.parametrize(
    "error,code",
    [
        (httpx.ReadTimeout("SECRET"), "LLM_TIMEOUT"),
        (httpx.ConnectTimeout("SECRET"), "LLM_TIMEOUT"),
        (httpx.ConnectError("SECRET"), "LLM_UNAVAILABLE"),
        (ConnectionError("SECRET"), "LLM_UNAVAILABLE"),
        (KeyboardInterrupt(), "ANSWER_CANCELLED"),
    ],
)
def test_transport_errors_never_retried_cleanup_and_locks(indexed, llm_http, error, code):
    def fail(sent, n):
        raise error

    llm_http["reply"] = fail
    with pytest.raises(AnswerError) as caught:
        AnswerService(indexed[0]).ask("SECRET")
    assert caught.value.code == code and "SECRET" not in str(caught.value)
    assert len(llm_http["chats"]) == 1 and llm_http["closed"] == llm_http["clients"]
    assert_unlocked(indexed[0])


@pytest.mark.parametrize(
    "status,body",
    [(500, {"error": "PRIVATE"}), (404, []), (307, {"error": "PRIVATE"}), (400, None)],
)
def test_http_error_and_sdk_parser_failure_are_controlled_no_retry(indexed, llm_http, status, body):
    llm_http["reply"] = lambda sent, n: httpx.Response(status, content=json.dumps(body))
    with pytest.raises(AnswerError) as caught:
        AnswerService(indexed[0]).ask("query")
    assert "PRIVATE" not in str(caught.value) and len(llm_http["chats"]) == 1
    assert caught.value.code in {"LLM_UNAVAILABLE", "LLM_INVALID_RESPONSE"}
    assert llm_http["closed"] == llm_http["clients"]


@pytest.mark.parametrize(
    "key,value,code",
    [
        ("prompt_eval_count", True, "LLM_INVALID_RESPONSE"),
        ("prompt_eval_count", "300", "LLM_INVALID_RESPONSE"),
        ("prompt_eval_count", 0, "LLM_INVALID_RESPONSE"),
        ("prompt_eval_count", 10000, "LLM_BUDGET"),
        ("eval_count", 513, "LLM_BUDGET"),
        ("eval_count", 1.0, "LLM_INVALID_RESPONSE"),
        ("done", False, "LLM_INVALID_RESPONSE"),
        ("done_reason", "length", "LLM_INCOMPLETE"),
        ("model", "other", "LLM_INVALID_RESPONSE"),
    ],
)
def test_runtime_counts_and_incomplete_or_wrong_model_rejected_no_retry(
    indexed, llm_http, key, value, code
):
    llm_http["reply"] = lambda sent, n: {**valid_response(sent), key: value}
    with pytest.raises(AnswerError) as caught:
        AnswerService(indexed[0]).ask("q")
    assert caught.value.code == code and len(llm_http["chats"]) == 1


@pytest.mark.parametrize(
    "message",
    [
        None,
        [],
        {"role": "user", "content": "x"},
        {"role": "assistant", "content": 1},
        {"role": "assistant", "content": "{}", "thinking": "x"},
        {"role": "assistant", "content": "{}", "tool_calls": [{"function": {"name": "evil"}}]},
    ],
)
def test_invalid_raw_message_rejected_before_sdk_coercion(indexed, llm_http, message):
    llm_http["reply"] = lambda sent, n: {**valid_response(sent), "message": message}
    with pytest.raises(AnswerError, match="LLM_INVALID_RESPONSE"):
        AnswerService(indexed[0]).ask("q")
    assert len(llm_http["chats"]) == 1


@pytest.mark.parametrize(
    "override",
    [
        {"template": "unknown"},
        {"system": "extra"},
        {"model_info": {}},
        {"messages": [{"role": "user", "content": "hidden"}]},
        {"modelfile": "FROM x\nMESSAGE user injected\n"},
    ],
)
def test_unknown_template_tokenizer_or_hidden_prompt_fails_before_chat(indexed, llm_http, override):
    llm_http["show_override"] = override
    with pytest.raises(AnswerError, match="LLM_PROFILE"):
        AnswerService(indexed[0]).ask("q")
    assert not llm_http["chats"] and llm_http["closed"] == llm_http["clients"]


def test_model_digest_changes_after_generation_rejected(indexed, llm_http):
    llm_http["change_profile"] = True
    with pytest.raises(AnswerError, match="LLM_MODEL_CHANGED"):
        AnswerService(indexed[0]).ask("q")
    assert len(llm_http["chats"]) == 1


def test_metadata_timeout_no_chat_cleanup(indexed, llm_http):
    llm_http["metadata_error"] = httpx.ReadTimeout("PRIVATE")
    with pytest.raises(AnswerError, match="LLM_TIMEOUT"):
        AnswerService(indexed[0]).ask("q")
    assert not llm_http["chats"] and llm_http["closed"] == llm_http["clients"]


@pytest.mark.parametrize(
    "query,k", [("", None), ("x" * 2001, None), ("q", True), ("q", 21), ("\ud800", None), ("q", 0)]
)
def test_bad_inputs_before_io(indexed, monkeypatch, query, k):
    monkeypatch.setattr(answer, "index_lock", lambda *a, **kw: pytest.fail("No I/O"))
    with pytest.raises(AnswerError, match="SEARCH_INPUT"):
        AnswerService(indexed[0]).ask(query, k)


def test_empty_admissible_context_skips_llm_and_no_score_policy(indexed, llm_http, monkeypatch):
    monkeypatch.setattr(SearchService, "_search_locked", lambda *a: ())
    result = AnswerService(indexed[0]).ask("q")
    assert result.status == "insufficient_evidence" and not result.sources
    assert result.models_used.llm is None and not llm_http["requests"]


def test_insufficient_reply_has_no_sources(indexed, llm_http):
    content = json.dumps(
        {"status": "insufficient_evidence", "answer": "Not stated.", "citations": []}
    )
    llm_http["reply"] = lambda sent, n: valid_response(sent, content)
    result = AnswerService(indexed[0]).ask("q")
    assert result.status == "insufficient_evidence" and not result.sources


def test_source_change_during_generation_and_locks_held_through_close(indexed, llm_http):
    settings = indexed[0]

    def changed(sent, n):
        with pytest.raises(Exception, match="INDEX_BUSY"):
            with index_lock(settings.index_dir, exclusive=True):
                pass
        with pytest.raises(Exception, match="AI_BUSY"):
            with ai_lock(settings.index_dir):
                pass
        (settings.docs_dir / "a.md").write_text("changed")
        return valid_response(sent)

    llm_http["reply"] = changed
    with pytest.raises(AnswerError, match="SEARCH_CHANGED"):
        AnswerService(settings).ask("q")
    assert_unlocked(settings)


def test_template_fixture_identity_and_conservative_literal_frame():
    assert hashlib.sha256(TEMPLATE.encode()).hexdigest() == QWEN_TEMPLATE_SHA256
    # Over-estimate without counting specials as 1: markers/roles LF + think off,
    # extra end-of-turn/BOS/EOS out of caution, no tools or history/Modelfile MESSAGE.
    frame = (
        "<|im_start|>system\n\n\n<|im_end|>\n<|im_start|>user\n<|im_end|>\n"
        "<|im_start|>assistant\n<think>\n</think>\n\n/no_think\n<|im_end|><|endoftext|>"
    )
    assert len(frame.encode()) < 256


def test_counted_generation_suffix_reduces_admission_and_reserves_retry(indexed):
    settings = indexed[0]
    hits = SearchService(settings).search("q", 20)
    original = build_context("q", hits, settings)
    bounded = build_context(
        "q",
        hits,
        settings,
        system_suffix=GENERATION_INSTRUCTIONS + RETRY_INSTRUCTION,
        reserved_extra_tokens=answer.FORMAT_RESERVE_TOKENS,
    )
    assert bounded.estimated_total_tokens <= 4096
    assert bounded.reserved_template_tokens == 256 + answer.FORMAT_RESERVE_TOKENS
    assert answer.FORMAT_RESERVE_TOKENS == len(answer.REPLY_FORMAT_JSON.encode())
    assert len(bounded.fragments) <= len(original.fragments)
    assert bounded.messages[0].content.endswith(RETRY_INSTRUCTION)


def test_cli_json_safe_sources_and_controlled_error(indexed, llm_http, monkeypatch, capsys):
    import docvernia.config as config

    monkeypatch.setattr(config, "load_settings", lambda: indexed[0])
    assert cli.main(["ask", "q", "--top-k", "2"]) == 0
    out = capsys.readouterr()
    data = json.loads(out.out)
    assert data["status"] == "answered" and len(data["sources"]) == 1 and not out.err
    monkeypatch.setattr(
        AnswerService, "ask", lambda *a, **kw: (_ for _ in ()).throw(AnswerError("LLM_TIMEOUT"))
    )
    assert cli.main(["ask", "SECRET"]) == 1
    out = capsys.readouterr()
    assert json.loads(out.err)["code"] == "LLM_TIMEOUT"
    assert not out.out and "SECRET" not in out.err


@pytest.mark.parametrize("mode", ["excluded", "duplicate"])
def test_no_repair_of_excluded_or_duplicate_citations(indexed, llm_http, mode):
    settings = indexed[0]
    all_hits = SearchService(settings).search("q", 20)

    def malicious(sent, n):
        selected = json.loads(sent["messages"][1]["content"])["fragments"]
        ids = {r["chunk_id"] for r in selected}
        excluded = next(h.chunk_id for h in all_hits if h.chunk_id not in ids)
        citations = [excluded] if mode == "excluded" else [selected[0]["chunk_id"]] * 2
        return valid_response(
            sent, json.dumps({"status": "answered", "answer": "a", "citations": citations})
        )

    llm_http["reply"] = malicious
    with pytest.raises(AnswerError, match="LLM_INVALID_RESPONSE"):
        AnswerService(settings).ask("q", 20)
    assert len(llm_http["chats"]) == 2


def test_all_oversized_fragments_no_chat_and_whole_query_preserved(indexed, llm_http, monkeypatch):
    hit = SearchService(indexed[0]).search("q", 1)[0]
    monkeypatch.setattr(
        SearchService, "_search_locked", lambda *a: (replace(hit, text="x" * 100000),)
    )
    result = AnswerService(indexed[0]).ask("a" * 200)
    assert result.status == "insufficient_evidence" and not llm_http["requests"]
    assert result.models_used.llm is None


def test_unicode_query_exceeds_prompt_budget_without_chat(indexed, llm_http):
    with pytest.raises(AnswerError, match="CONTEXT_BUDGET"):
        AnswerService(indexed[0]).ask("漢" * 2000)
    assert not llm_http["requests"]
    assert_unlocked(indexed[0])


@pytest.mark.parametrize("bad", [[], None, "bad", 100])
def test_raw_response_nonobject_fails_without_retry(indexed, llm_http, bad):
    llm_http["reply"] = lambda sent, n: (
        httpx.Response(200, json=bad) if bad is not None else (httpx.Response(200, content="null"))
    )
    with pytest.raises(AnswerError, match="LLM_INVALID_RESPONSE"):
        AnswerService(indexed[0]).ask("q")
    assert len(llm_http["chats"]) == 1 and llm_http["closed"] == llm_http["clients"]


def test_per_phase_timeout_and_no_environment_credentials(indexed, llm_http, monkeypatch):
    monkeypatch.setenv("OLLAMA_API_KEY", "PRIVATE")
    monkeypatch.setenv("HTTP_PROXY", "http://external.invalid:9999")
    monkeypatch.setenv("HTTPS_PROXY", "http://external.invalid:9999")
    assert AnswerService(indexed[0]).ask("q").status == "answered"
    for request in llm_http["requests"]:
        assert request.url.host == "127.0.0.1"
        assert request.extensions["timeout"] == {
            k: 120.0 for k in ("connect", "read", "write", "pool")
        }
        assert "authorization" not in request.headers


def test_cli_config_and_cancel_codes(indexed, monkeypatch, capsys):
    import docvernia.config as config

    monkeypatch.setattr(
        config, "load_settings", lambda: (_ for _ in ()).throw(ValueError("PRIVATE"))
    )
    assert cli.main(["ask", "q"]) == 2
    out = capsys.readouterr()
    assert not out.out and "PRIVATE" not in out.err
    monkeypatch.setattr(config, "load_settings", lambda: indexed[0])
    monkeypatch.setattr(
        AnswerService, "ask", lambda *a: (_ for _ in ()).throw(AnswerError("ANSWER_CANCELLED"))
    )
    assert cli.main(["ask", "q"]) == 130
    assert json.loads(capsys.readouterr().err)["code"] == "ANSWER_CANCELLED"


@pytest.mark.parametrize(
    "models",
    [
        [],
        [{"model": "qwen3:4b", "digest": "bad"}],
        [{"model": "qwen3:4b", "digest": "a" * 64, "remote_host": "https://private.invalid"}],
        [{"model": "qwen3:4b", "digest": "a" * 64, "remote_model": "remote"}],
        [{"model": "qwen3:4b", "digest": "a" * 64}, {"model": "qwen3:4b", "digest": "b" * 64}],
    ],
)
def test_missing_ambiguous_remote_or_unknown_digest_llm_no_show_or_chat(indexed, llm_http, models):
    llm_http["tags_override"] = {"models": models}
    with pytest.raises(AnswerError, match="LLM_PROFILE"):
        AnswerService(indexed[0]).ask("q")
    assert not llm_http["chats"]
    assert [r.url.path for r in llm_http["requests"]] == ["/api/tags"]


@pytest.mark.parametrize("stage", ["async", "adapter"])
def test_sync_client_closed_on_partial_factory_failure(indexed, llm_http, monkeypatch, stage):
    def fail(*a, **kw):
        raise ValueError("PRIVATE")

    monkeypatch.setattr(local_models, "AsyncClient" if stage == "async" else "LocalOllama", fail)
    with pytest.raises(AnswerError, match="LLM_INVALID_RESPONSE"):
        AnswerService(indexed[0]).ask("q")
    assert llm_http["closed"] == llm_http["clients"] and not llm_http["requests"]
    assert_unlocked(indexed[0])


@pytest.mark.parametrize("suffix", [None, True, "\x00", "\ud800", "x" * 65537])
def test_trusted_suffix_still_strict_utf8_bounded(indexed, suffix):
    with pytest.raises(ContextError, match="CONTEXT_INPUT"):
        build_context("q", (), indexed[0], system_suffix=suffix)


def test_suffix_budget_counts_before_fragment_admission(indexed):
    hit = SearchService(indexed[0]).search("q", 1)[0]
    baseline = build_context("q", [hit], indexed[0])
    adjusted = build_context("q", [hit], indexed[0], system_suffix="x" * 2500)
    assert baseline.citation_ids == (hit.chunk_id,)
    assert not adjusted.fragments and adjusted.excluded_ids == (hit.chunk_id,)
    assert adjusted.messages[0].content.endswith("x" * 2500)
    assert adjusted.estimated_total_tokens <= indexed[0].llm_context_size


@pytest.mark.parametrize("reserve", [True, None, -1, 1.0, 65537])
def test_extra_reserve_rejects_noninteger_negative_or_unbounded(indexed, reserve):
    with pytest.raises(ContextError, match="CONTEXT_INPUT"):
        build_context("q", (), indexed[0], reserved_extra_tokens=reserve)


def test_format_extra_reserve_used_for_admission_final_guard_and_accounting(indexed):
    hit = SearchService(indexed[0]).search("q", 1)[0]
    baseline = build_context("q", [hit], indexed[0])
    reserve = indexed[0].llm_context_size - baseline.estimated_total_tokens
    exact = build_context("q", [hit], indexed[0], reserved_extra_tokens=reserve)
    beyond = build_context("q", [hit], indexed[0], reserved_extra_tokens=reserve + 1)
    assert exact.estimated_total_tokens == indexed[0].llm_context_size
    assert exact.citation_ids == (hit.chunk_id,) and not beyond.fragments
    assert beyond.reserved_template_tokens == 256 + reserve + 1
    assert beyond.excluded_ids == (hit.chunk_id,)


def test_qwen35_profile_accepted(indexed, llm_http):
    assert hashlib.sha256(TEMPLATE_35.encode()).hexdigest() == QWEN35_TEMPLATE_SHA256
    llm_http["show_override"] = {"template": TEMPLATE_35, "model_info": TOKENIZER_35}
    assert AnswerService(indexed[0]).ask("q").status == "answered"
    assert llm_http["chats"][0]["think"] is False


@pytest.mark.parametrize(
    "override",
    [
        {"template": TEMPLATE_35},
        {"model_info": TOKENIZER_35},
        {"template": TEMPLATE_35 + " ", "model_info": TOKENIZER_35},
        {
            "template": TEMPLATE_35,
            "model_info": {**TOKENIZER_35, "tokenizer.ggml.add_bos_token": True},
        },
    ],
)
def test_mixed_or_modified_profiles_fail_before_chat(indexed, llm_http, override):
    llm_http["show_override"] = override
    with pytest.raises(AnswerError, match="LLM_PROFILE"):
        AnswerService(indexed[0]).ask("q")
    assert not llm_http["chats"]
