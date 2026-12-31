"""Local sync orchestration: retrieval + at most two attempts, no network loops."""

import hashlib
import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Literal

import httpx
from llama_index.core.llms import ChatMessage
from ollama import ResponseError
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from docvernia.config import Settings
from docvernia.context import BuiltContext, ContextError, ContextMessage, build_context
from docvernia.corpus import CorpusError, read_corpus
from docvernia.doctor import DoctorError
from docvernia.embeddings import EmbeddingError
from docvernia.generations import ai_lock, index_lock, read_active
from docvernia.local_models import LLMResponseError, LocalOllama, create_llm
from docvernia.manifest import StorageError, canonical_model, corpus_fingerprint
from docvernia.search import SearchError, SearchHit, SearchService

# Profiles inspected through /api/show: Qwen ChatML, two messages, no tools,
# images, history or BOS, byte-level BPE. Do not assume this for another template.
QWEN_TEMPLATE_SHA256 = "2d54db2b9bb29ce7db54fea63a891f5859603813c555b1f88b5e0994652897f9"
QWEN35_TEMPLATE_SHA256 = "7f0e529032c25183bcd66c7f238da2d377f43be754a94e2725a58c4e16d2ed67"
# Template hash -> tokenizer metadata. The Qwen3.5 GGUF does not declare add_bos_token.
LLM_PROFILES = {
    QWEN_TEMPLATE_SHA256: ("gpt2", "qwen2", False),
    QWEN35_TEMPLATE_SHA256: ("gpt2", "qwen35", None),
}
RETRY_INSTRUCTION = (
    "\nThe previous output was invalid. Correct the JSON structure and allowed citations."
)
INSUFFICIENT_MESSAGE = "I could not find enough information in the indexed documentation"
SUFFICIENCY_INSTRUCTIONS = (
    "\nSupport EVERY requested fact or return insufficient_evidence, not a partial answer. "
    "Mentions/questions/directives are not support; explicit absence can answer whether specified."
)


class AnswerError(Exception):
    def __init__(self, code: str, message: str = "Could not validate the local answer.") -> None:
        self.code = code
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True)
class ModelsUsed:
    llm: str | None
    embedding: str


@dataclass(frozen=True)
class Answer:
    status: Literal["answered", "insufficient_evidence"]
    answer: str
    sources: tuple[SearchHit, ...]
    elapsed_ms: int
    models_used: ModelsUsed


@dataclass(frozen=True)
class AnswerObservation:
    """Internal evaluation snapshot; never contains gold or changes the public Answer."""

    hits: tuple[SearchHit, ...]
    context: BuiltContext | None
    corpus_fingerprint: str
    generation: str
    manifest_fingerprint: str


def _notify(observer: Callable[[AnswerObservation], None], event: AnswerObservation) -> None:
    try:
        observer(event)
    except Exception:
        raise AnswerError("EVAL_OBSERVER_FAILED") from None


class _Reply(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    status: Literal["answered", "insufficient_evidence"]
    answer: str = Field(min_length=1, max_length=65536)
    citations: list[str] = Field(max_length=20)

    @model_validator(mode="after")
    def valid(self) -> "_Reply":
        if (
            not self.answer.strip()
            or "\x00" in self.answer
            or len(set(self.citations)) != len(self.citations)
            or (self.status == "answered" and not self.citations)
            or (self.status == "insufficient_evidence" and self.citations)
        ):
            raise ValueError("Invalid reply")
        self.answer.encode("utf-8", errors="strict")
        return self


# The same schema guides the grammar and the prompt; it does not replace local validation.
REPLY_FORMAT = _Reply.model_json_schema()
REPLY_FORMAT_JSON = json.dumps(REPLY_FORMAT, ensure_ascii=True, separators=(",", ":"))
FORMAT_RESERVE_TOKENS = len(REPLY_FORMAT_JSON.encode("utf-8"))
GENERATION_INSTRUCTIONS = (
    "\nReturn only JSON matching this schema: "
    + REPLY_FORMAT_JSON
    + "\nUse one short factual sentence and the smallest supporting set "
    "of exact included chunk_ids. "
    "For answered require citations; for insufficient_evidence use []. Never invent facts or IDs."
    + SUFFICIENCY_INSTRUCTIONS
)


def _object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _constant(value: str) -> None:
    raise ValueError("Nonfinite JSON")


def _parse(content: str, context: BuiltContext) -> _Reply:
    if len(content.encode("utf-8", errors="strict")) > 65536:
        raise ValueError("Response too large")
    reply = _Reply.model_validate(
        json.loads(content, object_pairs_hook=_object, parse_constant=_constant)
    )
    if not set(reply.citations) <= set(context.citation_ids):
        raise ValueError("Unknown citation")
    return reply


def _profile(llm: LocalOllama) -> tuple[str, str]:
    """Metadata only; unknown templates fail closed before chat, no auto-download."""
    model = canonical_model(llm.model)
    matches = [m for m in llm.client.list().models if canonical_model(m.model) == model]
    digests = {m.digest for m in matches}
    if len(digests) != 1:
        raise AnswerError("LLM_PROFILE")
    digest = next(iter(digests))
    if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
        raise AnswerError("LLM_PROFILE")
    info = llm.client.show(model).model_dump(by_alias=True)
    template = info.get("template")
    tokenizer = info.get("model_info") or {}
    if not isinstance(template, str):
        raise AnswerError("LLM_PROFILE")
    expected = LLM_PROFILES.get(hashlib.sha256(template.encode()).hexdigest())
    if (
        expected is None
        or tokenizer.get("tokenizer.ggml.model") != expected[0]
        or tokenizer.get("tokenizer.ggml.pre") != expected[1]
        or tokenizer.get("tokenizer.ggml.add_bos_token") is not expected[2]
        or info.get("system")
        or re.search(r"(?m)^MESSAGE\s", info.get("modelfile") or "")
    ):
        raise AnswerError("LLM_PROFILE")
    return model, digest


def _metrics(raw: dict, context: BuiltContext, settings: Settings, model: str) -> None:
    if not isinstance(raw, dict) or canonical_model(raw.get("model")) != model:
        raise AnswerError("LLM_INVALID_RESPONSE")
    prompt, output = raw.get("prompt_eval_count"), raw.get("eval_count")
    if (
        type(prompt) is not int
        or type(output) is not int
        or prompt <= 0
        or output <= 0
        or raw.get("done") is not True
    ):
        raise AnswerError("LLM_INVALID_RESPONSE")
    if (
        prompt > context.estimated_input_tokens + context.reserved_template_tokens
        or output > settings.llm_max_output_tokens
        or prompt + settings.llm_max_output_tokens > settings.llm_context_size
    ):
        raise AnswerError("LLM_BUDGET")
    if raw.get("done_reason") != "stop":
        raise AnswerError("LLM_INCOMPLETE")


def _generate(context: BuiltContext, settings: Settings) -> tuple[_Reply, str]:
    llm = create_llm(settings)
    try:
        profile = _profile(llm)
        for attempt in range(2):
            # The selection was made with the longest suffix; retry adds no history,
            # rejected answer, diagnostics or new IDs. Only a fixed instruction.
            messages = context.messages
            if attempt == 0:
                system = messages[0].content.removesuffix(RETRY_INSTRUCTION)
                messages = (ContextMessage("system", system), messages[1])
            estimate = sum(len(m.content.encode("utf-8")) for m in messages)
            current = replace(context, messages=messages, estimated_input_tokens=estimate)
            if current.estimated_total_tokens > settings.llm_context_size:
                raise AnswerError("LLM_BUDGET")
            response = llm.chat(
                [ChatMessage(role=m.role, content=m.content) for m in messages], format=REPLY_FORMAT
            )
            _metrics(response.raw, current, settings, profile[0])
            if _profile(llm) != profile:
                raise AnswerError("LLM_MODEL_CHANGED")
            try:
                reply = _parse(response.message.content, context)
            except (ValueError, TypeError, UnicodeError, ValidationError):
                if attempt == 1:
                    raise AnswerError("LLM_INVALID_RESPONSE") from None
            else:
                return reply, profile[0]
        raise AnswerError("LLM_INVALID_RESPONSE")  # pragma: no cover
    finally:
        llm.close()


class AnswerService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def ask(self, query: str, top_k: int | None = None) -> Answer:
        return self._ask(query, top_k)

    def _ask(
        self,
        query: str,
        top_k: int | None = None,
        *,
        observer: Callable[[AnswerObservation], None] | None = None,
    ) -> Answer:
        started = time.monotonic()
        search = SearchService(self._settings)
        try:
            limit = search._validate(query, top_k)
            with index_lock(self._settings.index_dir):
                with ai_lock(self._settings.index_dir):
                    fingerprint = corpus_fingerprint(read_corpus(self._settings).documents)
                    active = read_active(self._settings.index_dir) if observer is not None else None
                    hits = search._search_locked(query, limit)
                    if observer is not None:
                        observation = AnswerObservation(
                            hits, None, fingerprint, active.generation, active.manifest_sha256
                        )
                        _notify(observer, observation)
                    context = build_context(
                        query,
                        hits,
                        self._settings,
                        system_suffix=GENERATION_INSTRUCTIONS + RETRY_INSTRUCTION,
                        # The schema is counted in system and another copy of its size is
                        # also reserved for the local server's format/control field.
                        reserved_extra_tokens=FORMAT_RESERVE_TOKENS,
                    )
                    if observer is not None:
                        _notify(observer, replace(observation, context=context))
                    if context.fragments:
                        reply, model = _generate(context, self._settings)
                        lookup = {hit.chunk_id: hit for hit in context.fragments}
                        sources = tuple(lookup[citation] for citation in reply.citations)
                    else:
                        reply = _Reply(
                            status="insufficient_evidence",
                            answer=INSUFFICIENT_MESSAGE,
                            citations=[],
                        )
                        model, sources = None, ()
                    if corpus_fingerprint(read_corpus(self._settings).documents) != fingerprint:
                        raise AnswerError("SEARCH_CHANGED")
                    return Answer(
                        reply.status,
                        INSUFFICIENT_MESSAGE
                        if reply.status == "insufficient_evidence"
                        else reply.answer,
                        sources,
                        int((time.monotonic() - started) * 1000),
                        ModelsUsed(model, canonical_model(self._settings.embed_model)),
                    )
        except AnswerError:
            raise
        except (
            SearchError,
            StorageError,
            CorpusError,
            ContextError,
            DoctorError,
            EmbeddingError,
        ) as error:
            raise AnswerError(error.code) from None
        except LLMResponseError as error:
            raise AnswerError(
                "LLM_PROFILE" if str(error) == "LLM_PROFILE" else "LLM_INVALID_RESPONSE"
            ) from None
        except (httpx.TimeoutException, TimeoutError):
            raise AnswerError("LLM_TIMEOUT") from None
        except (httpx.HTTPError, ConnectionError, ResponseError):
            raise AnswerError("LLM_UNAVAILABLE") from None
        except KeyboardInterrupt:
            raise AnswerError("ANSWER_CANCELLED") from None
        except Exception:
            raise AnswerError("LLM_INVALID_RESPONSE") from None
