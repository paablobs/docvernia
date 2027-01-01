"""Evaluation runner: fixture logic by default; real inference requires an explicit opt-in.

Gold stays in this module, never in the answering path. Reports contain private
question/source text: exclusive creation, mode0600, atomic per-case checkpoints.
"""

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import platform
import re
import statistics
import subprocess
import sys
import tempfile
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SCORING_VERSION = "document-first4-chunks-v1"


class EvaluationError(Exception):
    pass


class Evidence(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    document_id: str = Field(pattern=r"^doc_[0-9a-f]{64}$")
    path: str = Field(pattern=r"^[0-9]{2}-[a-z-]+\.md$")
    start_line: int = Field(ge=1)
    end_line: int = Field(ge=1)
    quote: str = Field(min_length=1)


# Canonical abstention text(s) of earlier product versions. The frozen Spanish dataset records the
# Spanish text the evaluated product returned; it stays valid input and is not rewritten.
LEGACY_INSUFFICIENT_MESSAGES = ("No encontré información suficiente en la documentación indexada",)


class Case(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    schema_version: Literal[1]
    id: str = Field(pattern=r"^(dev|eval)-(0[1-9]|10)$")
    split: Literal["development", "evaluation"]
    language: Literal["es", "en"]
    tags: tuple[Literal["paraphrase", "identifier", "code", "unsupported", "partial"], ...]
    question: str = Field(min_length=1, max_length=2000)
    expected_status: Literal["answered", "insufficient_evidence"]
    reference_answer: str = Field(min_length=1, max_length=4000)
    expected_document_ids: tuple[str, ...]
    expected_paths: tuple[str, ...]
    evidence: tuple[Evidence, ...]
    abstention_reason: str | None
    corpus_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")

    @field_validator("schema_version", mode="before")
    @classmethod
    def version_integer(cls, value):
        if type(value) is not int:
            raise ValueError("Invalid version")
        return value

    @model_validator(mode="after")
    def correspondence(self):
        from docvernia.answer import INSUFFICIENT_MESSAGE

        if (
            type(self.schema_version) is not int
            or not self.tags
            or len(set(self.tags)) != len(self.tags)
        ):
            raise ValueError("Invalid version/tags")
        if self.id[:3] != ("dev" if self.split == "development" else "eva"):
            raise ValueError("Invalid split")
        if len(self.expected_paths) != len(set(self.expected_paths)):
            raise ValueError("Duplicate paths")
        ids = tuple("doc_" + digest(path.encode()) for path in self.expected_paths)
        if ids != self.expected_document_ids:
            raise ValueError("Invalid document identity")
        if self.expected_status == "answered":
            if not ids or not self.evidence or self.abstention_reason is not None:
                raise ValueError("Missing gold")
            if {e.path for e in self.evidence} != set(self.expected_paths):
                raise ValueError("Invalid evidence coverage")
            if {"unsupported", "partial"} & set(self.tags):
                raise ValueError("Invalid answerable tags")
        elif (
            ids
            or self.evidence
            or not self.abstention_reason
            or self.reference_answer not in (INSUFFICIENT_MESSAGE, *LEGACY_INSUFFICIENT_MESSAGES)
            or "unsupported" not in self.tags
        ):
            raise ValueError("Invalid negative")
        return self


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise EvaluationError("EVAL_DUPLICATE_KEY")
        result[key] = value
    return result


def _json(raw: str):
    def reject(value):
        raise EvaluationError("EVAL_NONFINITE")

    return json.loads(raw, object_pairs_hook=_object, parse_constant=reject)


def load_cases(path: Path, settings) -> tuple[list[Case], dict]:
    from docvernia.corpus import read_corpus
    from docvernia.manifest import corpus_fingerprint

    if path.stat().st_size > 1048576:
        raise EvaluationError("EVAL_DATASET_SIZE")
    raw = path.read_bytes()
    cases = []
    for line in raw.decode("utf-8", errors="strict").splitlines():
        _json(line)  # Reject duplicates/nonfinite before Pydantic's JSON parser.
        cases.append(Case.model_validate_json(line))
    if (
        len(cases) != 20
        or len({c.id for c in cases}) != 20
        or len({c.question for c in cases}) != 20
    ):
        raise EvaluationError("EVAL_DATASET_COUNTS")
    for split in ("development", "evaluation"):
        chosen = [c for c in cases if c.split == split]
        if len(chosen) != 10 or sum(c.expected_status == "answered" for c in chosen) != 7:
            raise EvaluationError("EVAL_SPLIT_COUNTS")
    documents = read_corpus(settings).documents
    fingerprint = corpus_fingerprint(documents)
    sources = {d.path: d for d in documents}
    for case in cases:
        if case.corpus_fingerprint != fingerprint:
            raise EvaluationError("EVAL_CORPUS_CHANGED")
        for evidence in case.evidence:
            source = sources.get(evidence.path)
            if source is None or evidence.document_id != "doc_" + digest(evidence.path.encode()):
                raise EvaluationError("EVAL_EVIDENCE")
            # Physical CR/LF, not Unicode paragraph separators.
            import re

            lines = re.split(r"(?<=\n)|(?<=\r)(?!\n)", source.text)
            if (
                evidence.end_line < evidence.start_line
                or evidence.end_line > len(lines)
                or evidence.quote not in "".join(lines[evidence.start_line - 1 : evidence.end_line])
            ):
                raise EvaluationError("EVAL_EVIDENCE")
    schema = path.with_name("questions.schema.json")
    return cases, {
        "sha256": digest(raw),
        "schema_sha256": digest(schema.read_bytes()),
        "corpus_fingerprint": fingerprint,
    }


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def score(row: dict) -> dict:
    """Pure structural scoring. ID validity is not entailment or answer truth."""
    gold = set(row["expected_document_ids"])
    candidates = row["observation"].get("hits")
    docs = list(dict.fromkeys(h["document_id"] for h in (candidates or [])[:4]))
    rank = next((i for i, doc in enumerate(docs, 1) if doc in gold), None)
    prediction = row["prediction"]
    citations = prediction["sources"] if prediction else []
    admitted = {h["chunk_id"]: h for h in row["observation"].get("fragments", [])}
    seen = set()
    valid = 0
    for citation in citations:
        chunk = citation["chunk_id"]
        valid += chunk not in seen and admitted.get(chunk) == citation
        seen.add(chunk)
    positive = row["expected_status"] == "answered"
    status = prediction["status"] if prediction and not row["error"] else None
    return {
        "document_rank": rank if candidates is not None and positive else None,
        "hit_at_4": int(rank is not None) if positive and candidates is not None else None,
        "reciprocal_rank_at_4": (1 / rank if rank else 0)
        if positive and candidates is not None
        else None,
        "retrieval_observed": candidates is not None,
        "valid_citations": valid,
        "returned_citations": len(citations),
        "answered_all_citations_valid": bool(citations) and valid == len(citations)
        if status == "answered"
        else None,
        "correct_abstention": status == "insufficient_evidence" if not positive else None,
        "false_abstention": status == "insufficient_evidence" if positive else None,
        "expected_status_correct": status == row["expected_status"],
    }


def latency(rows):
    values = sorted(r["elapsed_ms"] for r in rows)
    return {
        "n": len(values),
        "mean_ms": statistics.mean(values) if values else None,
        "p50_ms": statistics.median(values) if values else None,
        "p95_ms": values[math.ceil(0.95 * len(values)) - 1] if values else None,
    }


def summarize(rows: list[dict]) -> dict:
    positives = [r for r in rows if r["expected_status"] == "answered"]
    negatives = [r for r in rows if r["expected_status"] == "insufficient_evidence"]
    metrics = [score(r) for r in rows]
    pos = [score(r) for r in positives]
    answered = [m for m in metrics if m["answered_all_citations_valid"] is not None]
    valid, total = (
        sum(m["valid_citations"] for m in metrics),
        sum(m["returned_citations"] for m in metrics),
    )
    abstentions = sum(score(r)["correct_abstention"] for r in negatives)
    hits, rr = (
        sum(m["hit_at_4"] or 0 for m in pos),
        sum(m["reciprocal_rank_at_4"] or 0 for m in pos),
    )
    return {
        "scope": "attempted_cases_only; incomplete reports are not comparable",
        "attempted": len(rows),
        "errors": sum(r["error"] is not None for r in rows),
        "answerable": len(positives),
        "unsupported": len(negatives),
        "retrieval_observed_answerable": sum(m["retrieval_observed"] for m in pos),
        "hits": hits,
        "hit_at_4_failure_penalized": ratio(hits, len(pos)),
        "reciprocal_rank_sum": rr,
        "mrr_at_4_failure_penalized": ratio(rr, len(pos)),
        "valid_citations": valid,
        "returned_citations": total,
        "citation_validity": ratio(valid, total),
        "answered_with_valid_citations": sum(m["answered_all_citations_valid"] for m in answered),
        "answered_cases": len(answered),
        "correct_abstentions": abstentions,
        "abstention_accuracy": ratio(abstentions, len(negatives)),
        "false_abstentions": sum(m["false_abstention"] for m in pos),
        "expected_status_accuracy": ratio(
            sum(m["expected_status_correct"] for m in metrics), len(rows)
        ),
        "latency_all": latency(rows),
        "latency_success": latency([r for r in rows if not r["error"]]),
        "latency_error": latency([r for r in rows if r["error"]]),
    }


class ReportFile:
    def __init__(self, path: Path, settings):
        self.path = path.resolve()
        if any(self.path.is_relative_to(p) for p in (settings.docs_dir, settings.index_dir)):
            raise EvaluationError("EVAL_REPORT_LOCATION")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.first = True

    def write(self, report: dict) -> None:
        fd, name = tempfile.mkstemp(prefix=".eval-", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(report, stream, ensure_ascii=True, allow_nan=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            if self.first:
                os.link(name, self.path)  # Atomic exclusive publication, no overwrite.
                self.first = False
            else:
                os.replace(name, self.path)
        finally:
            Path(name).unlink(missing_ok=True)


def run_cases(cases: list[dict], execute: Callable[[str], dict], report: dict, writer: ReportFile):
    report.update(state="running", selected_ids=[c["id"] for c in cases], rows=[])

    def checkpoint():
        report["summary"] = summarize(report["rows"])
        report["selected_count"] = len(cases)
        report["completed_count"] = len(report["rows"])
        report["unattempted_ids"] = [c["id"] for c in cases[len(report["rows"]) :]]
        report["updated_at"] = datetime.now(UTC).isoformat()
        writer.write(report)

    checkpoint()
    try:
        for case in cases:
            started = time.monotonic()
            try:
                result = execute(case["question"])  # Never pass gold to the adapter.
            except KeyboardInterrupt:
                report["state"] = "interrupted"
                break
            row = {**case, **result}
            row.setdefault("elapsed_ms", round((time.monotonic() - started) * 1000, 3))
            row["metrics"] = score(row)
            report["rows"].append(row)
            if row["error"] == "ANSWER_CANCELLED":
                report["state"] = "interrupted"
                break
            checkpoint()
        else:
            report["state"] = "completed"
    except BaseException:
        report["state"] = "interrupted"
        checkpoint()
        raise
    checkpoint()
    return report


def runtime(settings) -> dict:
    """Pre/post metadata observations, not inference-time attestations."""
    import httpx

    from docvernia.corpus import read_corpus
    from docvernia.generations import index_lock, read_active
    from docvernia.manifest import IndexManifest, canonical_model, corpus_fingerprint

    snapshot = {"index": None, "ollama": None}
    try:
        with index_lock(settings.index_dir):
            snapshot["corpus_fingerprint"] = corpus_fingerprint(read_corpus(settings).documents)
            active = read_active(settings.index_dir)
            path = (
                settings.index_dir / "generations" / active.generation / "index" / "manifest.json"
            )
            raw = path.read_bytes()
            manifest = IndexManifest.model_validate_json(raw)
            snapshot["index"] = {
                "active": active.model_dump(mode="json"),
                "manifest": manifest.model_dump(mode="json"),
                "manifest_hash_matches": digest(raw) == active.manifest_sha256,
            }
    except Exception:
        snapshot["index_error"] = "INDEX_METADATA_UNAVAILABLE"
    try:
        with httpx.Client(
            base_url=str(settings.ollama_base_url),
            trust_env=False,
            follow_redirects=False,
            timeout=settings.ollama_timeout_seconds,
        ) as client:
            version, tags = client.get("/api/version"), client.get("/api/tags")
            version.raise_for_status()
            tags.raise_for_status()
            current_version = _json(version.text)["version"]
            if not isinstance(current_version, str) or not current_version.strip():
                raise ValueError("Unknown version")
            data = _json(tags.text)["models"]
            snapshot["ollama"] = {
                "version": current_version,
                "models": [
                    {"name": m.get("name"), "digest": m.get("digest")}
                    for m in data
                    if canonical_model(m.get("name"))
                    in {canonical_model(settings.llm_model), canonical_model(settings.embed_model)}
                ],
            }
    except Exception:
        snapshot["ollama_error"] = "OLLAMA_METADATA_UNAVAILABLE"
    return snapshot


def _runtime_complete(snapshot: dict, settings, fingerprint: str) -> bool:
    from docvernia.manifest import canonical_model

    try:
        current = snapshot["ollama"]
        models = current["models"]
        expected = {canonical_model(settings.llm_model), canonical_model(settings.embed_model)}
        names = [canonical_model(model["name"]) for model in models]
        return (
            snapshot["index"]["manifest_hash_matches"] is True
            and snapshot.get("corpus_fingerprint") == fingerprint
            and isinstance(current["version"], str)
            and bool(current["version"].strip())
            and len(names) == len(expected)
            and set(names) == expected
            and all(
                isinstance(model.get("digest"), str)
                and re.fullmatch(r"(?:sha256:)?[0-9a-fA-F]{64}", model["digest"])
                for model in models
            )
        )
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def real_executor(settings):
    from dataclasses import asdict

    from docvernia.answer import AnswerError, AnswerService

    service = AnswerService(settings)

    def execute(question):
        observed = {}

        def collect(event):
            observed.update(
                hits=[asdict(h) for h in event.hits],
                corpus_fingerprint=event.corpus_fingerprint,
                generation=event.generation,
                manifest_fingerprint=event.manifest_fingerprint,
            )
            if event.context is not None:
                observed.update(
                    fragments=[asdict(h) for h in event.context.fragments],
                    excluded_ids=list(event.context.excluded_ids),
                    estimated_total_tokens=event.context.estimated_total_tokens,
                )

        started = time.monotonic()
        try:
            prediction = asdict(service._ask(question, settings.retrieval_top_k, observer=collect))
            error = None
        except AnswerError as failure:
            prediction, error = None, failure.code
        return {
            "prediction": prediction,
            "error": error,
            "observation": observed,
            "elapsed_ms": round((time.monotonic() - started) * 1000, 3),
        }

    return execute


def metadata(settings) -> dict:
    from dataclasses import asdict

    from docvernia.answer import GENERATION_INSTRUCTIONS, REPLY_FORMAT_JSON, RETRY_INSTRUCTION
    from docvernia.chunking import DEFAULT_CHUNKING_CONFIG
    from docvernia.context import SYSTEM_INSTRUCTIONS

    def git(*args):
        try:
            return subprocess.check_output(
                ["git", "-C", str(settings.root_dir), *args], stderr=subprocess.DEVNULL, text=True
            ).strip()
        except (OSError, subprocess.CalledProcessError):
            return None

    return {
        "python": platform.python_version(),
        "versions": {
            name: importlib.metadata.version(name)
            for name in (
                "docvernia",
                "llama-index-core",
                "llama-index-llms-ollama",
                "llama-index-embeddings-ollama",
                "chromadb",
                "ollama",
                "pydantic",
                "httpx",
            )
        },
        "git_head": git("rev-parse", "HEAD"),
        "git_dirty": bool(git("status", "--porcelain")),
        "tracked_diff_sha256": digest((git("diff", "HEAD") or "").encode()),
        "source_sha256": {
            name: digest(Path(__file__).with_name(name).read_bytes())
            for name in (
                "evaluation.py",
                "evaluation_fixtures.py",
                "answer.py",
                "context.py",
                "search.py",
                "local_models.py",
                "config.py",
            )
        },
        "seed": None,  # No seed is set by the production factory; never invent one.
        "params": {
            "top_k": settings.retrieval_top_k,
            "corpus_root": str(settings.docs_dir),
            "index_root": str(settings.index_dir),
            "context": settings.llm_context_size,
            "output": settings.llm_max_output_tokens,
            "timeout_per_phase": settings.ollama_timeout_seconds,
            "temperature": 0.0,
            "thinking": False,
            "keep_alive": 0,
            "truncate": False,
            "shift": False,
            "llm": settings.llm_model,
            "embedding": settings.embed_model,
            "chunking": asdict(DEFAULT_CHUNKING_CONFIG),
        },
        "prompt_sha256": digest(
            (SYSTEM_INSTRUCTIONS + GENERATION_INSTRUCTIONS + RETRY_INSTRUCTION).encode()
        ),
        "format_sha256": digest(REPLY_FORMAT_JSON.encode()),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fixtures", action="store_true", help="Synthetic offline logic; default")
    mode.add_argument("--real", action="store_true", help="Explicit Ollama inference")
    parser.add_argument("--split", choices=("development", "evaluation"), default="development")
    parser.add_argument(
        "--dataset",
        choices=("questions", "quality"),
        default="questions",
        help="quality: question set with evidence coverage; only with --real",
    )
    parser.add_argument("--allow-reserved", action="store_true")
    parser.add_argument("--limit", type=int, choices=range(1, 11), default=None)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    from docvernia.config import load_settings

    try:
        if args.real and args.split == "evaluation" and not args.allow_reserved:
            raise EvaluationError("EVAL_RESERVED_REQUIRES_OPT_IN")
        if args.dataset == "quality" and not args.real:
            raise EvaluationError("EVAL_QUALITY_REQUIRES_REAL")
        settings = load_settings()
        report = {
            "report_version": 1,
            "scoring_version": SCORING_VERSION,
            "mode": "real" if args.real else "synthetic_fixture",
            "created_at": datetime.now(UTC).isoformat(),
            "metadata": metadata(settings),
        }
        if args.real:
            if args.dataset == "quality":
                from docvernia import evidence

                cases, dataset, sources = evidence.load_quality_cases(
                    settings.root_dir / evidence.DATASET, settings
                )
                selected = [c for c in cases if c.split == args.split][: args.limit]
                inputs = [evidence.runner_input(c) for c in selected]
            else:
                cases, dataset = load_cases(settings.root_dir / "evals/questions.jsonl", settings)
                selected = [c for c in cases if c.split == args.split][: args.limit]
                inputs = [
                    {
                        "id": c.id,
                        "question": c.question,
                        "expected_status": c.expected_status,
                        "expected_document_ids": list(c.expected_document_ids),
                        "reference_answer": c.reference_answer,
                    }
                    for c in selected
                ]
            report.update(
                dataset=dataset,
                split=args.split,
                limit=args.limit,
                before=runtime(settings),
                provenance_comparable=False,
                provenance_issues=["POST_METADATA_PENDING"],
            )
            execute = real_executor(settings)
            if args.dataset == "quality":
                execute = evidence.scoring_executor(execute, selected, sources)
        else:
            from docvernia.evaluation_fixtures import cases as fixture_cases

            fixtures = fixture_cases()
            inputs = [
                {k: f[k] for k in ("id", "question", "expected_status", "expected_document_ids")}
                for f in fixtures
            ]
            by_question = {f["question"]: f["result"] for f in fixtures}
            execute = by_question.__getitem__
            report.update(
                dataset={
                    "sha256": digest(json.dumps(fixtures, sort_keys=True).encode()),
                    "identity": "synthetic-only",
                },
                latency_origin="synthetic_not_benchmark",
            )
        output = args.output or settings.root_dir / "evals/reports" / f"run-{uuid.uuid4().hex}.json"
        writer = ReportFile(output, settings)
        run_cases(inputs, execute, report, writer)
        if args.dataset == "quality":
            report["evidence_summary"] = evidence.summarize_evidence(report["rows"])
        if args.real and report["state"] == "completed":
            report["after"] = runtime(settings)
            report["metadata_stable"] = report["before"] == report["after"]
            issues = []
            if not report["metadata_stable"]:
                issues.append("PRE_POST_METADATA_CHANGED")
            for snapshot in (report["before"], report["after"]):
                if not _runtime_complete(snapshot, settings, dataset["corpus_fingerprint"]):
                    issues.append("RUNTIME_METADATA_INCOMPLETE")
            baseline = (report["before"].get("index") or {}).get("active", {})
            for row in report["rows"]:
                observed = row["observation"]
                if observed and (
                    observed.get("corpus_fingerprint") != dataset["corpus_fingerprint"]
                    or observed.get("generation") != baseline.get("generation")
                    or observed.get("manifest_fingerprint") != baseline.get("manifest_sha256")
                ):
                    issues.append("CASE_PROVENANCE_CHANGED")
            report["provenance_issues"] = sorted(set(issues))
            report["provenance_comparable"] = not issues
            writer.write(report)
        elif args.real:
            report.update(
                after=None,
                provenance_comparable=False,
                provenance_issues=["INTERRUPTED_NO_POST_METADATA"],
            )
            writer.write(report)
        print(
            json.dumps(
                {
                    "report": str(writer.path),
                    "state": report["state"],
                    "errors": report["summary"]["errors"],
                }
            )
        )
        return 130 if report["state"] == "interrupted" else 0
    except KeyboardInterrupt:
        # Includes cancellation during final metadata, after the last case.
        # Never leave a completed/comparable checkpoint or issue another request.
        if "writer" in locals() and not writer.first:
            report.update(
                state="interrupted",
                after=None,
                provenance_comparable=False,
                provenance_issues=["INTERRUPTED_NO_POST_METADATA"],
            )
            writer.write(report)
        print("EVAL_CANCELLED", file=sys.stderr)
        return 130
    except (EvaluationError, ValueError, OSError):
        print("EVAL_FAILED: invalid configuration/data/report", file=sys.stderr)
        return 2


if __name__ == "__main__":
    # Under -m this file is __main__; use the importable module so that its exceptions are the
    # same classes other modules raise.
    from docvernia.evaluation import main as run

    raise SystemExit(run())
