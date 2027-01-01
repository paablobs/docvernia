"""Offline fixtures: lossless coverage, identity and original coordinates."""

import builtins
import hashlib
import json
import os
import random
import subprocess
import sys
from dataclasses import FrozenInstanceError, asdict
from pathlib import Path

import pytest

from docvernia.chunking import (
    CHUNKING_VERSION,
    DEFAULT_CHUNKING_CONFIG,
    MAX_CHUNKS_PER_DOCUMENT,
    MAX_SECTIONS_PER_DOCUMENT,
    TOKEN_ESTIMATOR,
    ChunkedDocument,
    ChunkingConfig,
    chunk_document,
)
from docvernia.corpus import SourceDocument

FIXTURE = Path(__file__).parent / "fixtures" / "chunking" / "provenance.md"


def document(text: str, path: str = "docs/source.md") -> SourceDocument:
    return SourceDocument(path, text, len(text.encode("utf-8")))


def physical_lines(text: str) -> list[int]:
    """Independent per-character oracle; U+2028/VT are not physical line breaks."""
    result = []
    line = 1
    index = 0
    while index < len(text):
        if text[index : index + 2] == "\r\n":
            result.extend([line, line])
            index += 2
            line += 1
        else:
            result.append(line)
            if text[index] in "\r\n":
                line += 1
            index += 1
    return result


def assert_provenance(
    source: SourceDocument,
    result: ChunkedDocument,
    config: ChunkingConfig = DEFAULT_CHUNKING_CONFIG,
) -> None:
    lines = physical_lines(source.text)
    assert result.path == source.path
    assert result.size_bytes == source.size_bytes
    assert result.document_id == "doc_" + hashlib.sha256(source.path.encode()).hexdigest()
    assert result.content_hash == hashlib.sha256(source.text.encode()).hexdigest()
    assert result.chunking_fingerprint == config.fingerprint
    assert len({chunk.chunk_id for chunk in result.chunks}) == len(result.chunks)
    assert (
        "".join(source.text[s.start_offset : s.end_offset] for s in result.sections) == source.text
    )
    previous = -1
    for section in result.sections:
        assert section.start_line == lines[section.start_offset]
        assert section.end_line == lines[section.end_offset - 1]
        chunks = [chunk for chunk in result.chunks if chunk.section_index == section.index]
        assert chunks
        core_position = section.start_offset
        for chunk in chunks:
            assert chunk.path == source.path
            assert chunk.document_id == result.document_id
            assert chunk.heading == section.heading
            assert section.start_offset <= chunk.start_offset <= chunk.core_start_offset
            assert chunk.core_start_offset == core_position
            assert chunk.core_start_offset < chunk.end_offset <= section.end_offset
            assert chunk.start_offset > previous
            assert chunk.text == source.text[chunk.start_offset : chunk.end_offset]
            assert chunk.content_hash == hashlib.sha256(chunk.text.encode()).hexdigest()
            assert chunk.estimated_tokens == len(chunk.text.encode()) <= config.max_tokens
            overlap = source.text[chunk.start_offset : chunk.core_start_offset]
            assert chunk.overlap_tokens == len(overlap.encode()) <= config.overlap_tokens
            assert chunk.start_line == lines[chunk.start_offset]
            assert chunk.end_line == lines[chunk.end_offset - 1]
            assert (
                not source.text[max(0, chunk.start_offset - 1) : chunk.start_offset + 1] == "\r\n"
            )
            assert not source.text[max(0, chunk.end_offset - 1) : chunk.end_offset + 1] == "\r\n"
            core_position = chunk.end_offset
            previous = chunk.start_offset
        assert core_position == section.end_offset
        assert (
            "".join(source.text[c.core_start_offset : c.end_offset] for c in chunks)
            == (source.text[section.start_offset : section.end_offset])
        )


def test_fixture_repeated_headings_code_unicode_and_exact_lines() -> None:
    source = document(FIXTURE.read_bytes().decode("utf-8"))
    result = chunk_document(source)
    assert_provenance(source, result)
    assert result.title == "Guide"
    assert [(s.heading, s.level, s.start_line, s.end_line) for s in result.sections] == [
        ("", 0, 1, 2),
        ("Guide", 1, 3, 5),
        ("Repeated", 2, 6, 12),
        ("Repeated", 2, 13, 19),
        ("Résumé Setext", 2, 20, 23),
        ("End", 1, 24, 25),
    ]
    repeated = [c for c in result.chunks if c.heading == "Repeated"]
    assert {c.section_index for c in repeated} == {2, 3}
    assert len({c.chunk_id for c in repeated}) == len(repeated)


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
@pytest.mark.parametrize("final_newline", [False, True])
def test_physical_lines_bom_unicode_separators_and_final_terminator(
    newline: str,
    final_newline: bool,
) -> None:
    text = newline.join(["\ufeff# Title", "á😀é\u2028not-a-new-line\vstill-same", "## Other", "尾"])
    if final_newline:
        text += newline
    source = document(text)
    result = chunk_document(source)
    assert_provenance(source, result)
    assert result.title == "Title"
    assert [(s.start_line, s.end_line) for s in result.sections] == [(1, 2), (3, 4)]
    assert result.chunks[0].text.startswith("\ufeff# Title")


@pytest.mark.parametrize("text", ["", " ", "\n\n", "\r\n", "\ufeff", "\t \r\n\v"])
def test_empty_direct_input_has_no_chunks_but_nonempty_whitespace_is_lossless(text: str) -> None:
    source = document(text)
    result = chunk_document(source)
    assert_provenance(source, result)
    assert bool(result.chunks) == bool(text)
    assert result.title == "source"


@pytest.mark.parametrize(
    ("raw", "heading", "level"),
    [
        ("# Title", "Title", 1),
        ("   ### Title ###  ", "Title", 3),
        ("###### Six\t", "Six", 6),
        ("#", "", 1),
        ("##\t", "", 2),
        ("# ###", "", 1),
        ("# Text#", "Text#", 1),
        ("# Text \\#", "Text \\#", 1),
        ("#No space", "", 0),
        ("####### Too many", "", 0),
        ("    # Indented code", "", 0),
        ("\t# Tab code", "", 0),
        ("> # Quote", "", 0),
        ("- # List", "", 0),
    ],
)
def test_atx_subset(raw: str, heading: str, level: int) -> None:
    source = document(raw + "\nbody")
    result = chunk_document(source)
    assert_provenance(source, result)
    assert [(s.heading, s.level) for s in result.sections] == [(heading, level)]


@pytest.mark.parametrize(
    ("raw", "heading", "level"),
    [
        ("Heading\n===\n", "Heading", 1),
        ("  Heading \n --- \n", "Heading", 2),
        ("    code\n---\n", "", 0),
        (" \tcode\n---\n", "", 0),
        ("> quoted\n---\n", "", 0),
        ("- list\n---\n", "", 0),
        ("1. list\n---\n", "", 0),
        ("***\n---\n", "", 0),
        ("\u2028\n===\n", "\u2028", 1),
        ("١. Text\n===\n", "١. Text", 1),
        ("text\n-- --\n", "", 0),
        ("\n---\n", "", 0),
    ],
)
def test_single_line_setext_and_nonheadings(raw: str, heading: str, level: int) -> None:
    source = document(raw)
    result = chunk_document(source)
    assert_provenance(source, result)
    assert [(s.heading, s.level) for s in result.sections] == [(heading, level)]


def test_multiline_setext_is_explicitly_only_the_immediate_preceding_line() -> None:
    source = document("Preamble line\nLast title line\n===\nbody")
    result = chunk_document(source)
    assert_provenance(source, result)
    assert [(s.heading, s.start_line, s.end_line) for s in result.sections] == [
        ("", 1, 1),
        ("Last title line", 2, 4),
    ]


@pytest.mark.parametrize(
    ("opener", "inside", "closer"),
    [
        ("```python", "# Fake\nTitle\n===\n", "```"),
        ("~~~~text", "## Fake\n~~~\n```\n", "~~~~~"),
        ("   ```", "## Fake\n``` not-a-close\n", "   ````  "),
    ],
)
def test_matching_fences_ignore_headings_and_remain_whole(
    opener: str,
    inside: str,
    closer: str,
) -> None:
    block = opener + "\n" + inside + closer + "\n"
    source = document("# Actual\n" + "paragraph line\n" * 65 + block + "tail\n" * 30)
    result = chunk_document(source)
    assert_provenance(source, result)
    assert len(result.chunks) > 1
    assert [s.heading for s in result.sections] == ["Actual"]
    start = source.text.index(block)
    end = start + len(block)
    containing = []
    for chunk in result.chunks:
        if chunk.start_offset < end and chunk.end_offset > start:
            assert chunk.start_offset <= start and chunk.end_offset >= end
            containing.append(chunk)
    assert containing


def test_backtick_in_info_is_not_a_valid_fence_opener() -> None:
    source = document("```bad`info\n# Visible\nbody")
    result = chunk_document(source)
    assert_provenance(source, result)
    assert [s.heading for s in result.sections] == ["", "Visible"]


def test_unclosed_fence_hides_headers_until_eof() -> None:
    source = document("# Real\n~~~txt\n# Fake\n" + "code line\n" * 300)
    result = chunk_document(source)
    assert_provenance(source, result)
    assert [s.heading for s in result.sections] == ["Real"]
    assert len(result.chunks) > 1
    assert all(chunk.estimated_tokens <= 1200 for chunk in result.chunks)


def test_large_fence_and_oversized_unicode_line_are_split_without_synthetic_text() -> None:
    source = document("# Real\r\n```python\r\n# Fake\r\n" + "á😀é中文" * 900 + "\r\n```\r\n")
    result = chunk_document(source)
    assert_provenance(source, result)
    assert len(result.chunks) > 10
    assert [s.heading for s in result.sections] == ["Real"]
    assert any(chunk.overlap_tokens > 0 for chunk in result.chunks)
    # The opener may repeat through overlap, but is never added synthetically.
    cores = [source.text[c.core_start_offset : c.end_offset] for c in result.chunks]
    assert sum(core.count("```python") for core in cores) == 1
    for chunk in result.chunks:
        if "```python" in chunk.text:
            assert chunk.start_offset + chunk.text.index("```python") == source.text.index(
                "```python"
            )


def test_default_target_cap_and_exact_overlap_on_long_ascii_line() -> None:
    source = document("a" * 4400)
    result = chunk_document(source)
    assert_provenance(source, result)
    assert [c.core_start_offset for c in result.chunks] == [0, 1000, 2000, 3000, 4000]
    assert [c.estimated_tokens for c in result.chunks] == [1000, 1150, 1150, 1150, 550]
    assert [c.overlap_tokens for c in result.chunks] == [0, 150, 150, 150, 150]


def test_overlap_applies_to_normal_prose_lines_and_prefers_whole_lines_when_possible() -> None:
    source = document(("p" * 599 + "\n") * 8)
    result = chunk_document(source)
    assert_provenance(source, result)
    assert [c.overlap_tokens for c in result.chunks] == [0] + [150] * 7
    short_lines = chunk_document(document("line\n" * 900))
    assert_provenance(document("line\n" * 900), short_lines)
    assert all(c.overlap_tokens == 150 for c in short_lines.chunks[1:])
    assert all(c.text.startswith("line\n") for c in short_lines.chunks)


@pytest.mark.parametrize("overlap", [0, 1, 20, 50])
def test_overlap_never_crosses_section_and_has_strict_progress(overlap: int) -> None:
    config = ChunkingConfig(overlap_tokens=overlap)
    source = document("# Same\n" + "x" * 1200 + "\n# Same\n" + "y" * 1100)
    result = chunk_document(source, config)
    assert_provenance(source, result, config)
    for section in result.sections:
        first = next(c for c in result.chunks if c.section_index == section.index)
        assert first.overlap_tokens == 0
        assert first.start_offset == section.start_offset
    if overlap == 0:
        assert all(chunk.overlap_tokens == 0 for chunk in result.chunks)


@pytest.mark.parametrize("max_size", [4, 5, 7, 12, 32, 400])
def test_small_valid_budgets_and_crlf_are_always_progressing(max_size: int) -> None:
    config = ChunkingConfig(target_tokens=max_size, max_tokens=max_size, overlap_tokens=1)
    source = document("😀\r\ná\r\n" * 40)
    result = chunk_document(source, config)
    assert_provenance(source, result, config)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"target_tokens": 0},
        {"target_tokens": 3},
        {"target_tokens": 1201},
        {"max_tokens": 2},
        {"overlap_tokens": -1},
        {"overlap_tokens": 1000},
        {"target_tokens": True},
        {"max_tokens": 1200.0},
        {"overlap_tokens": "50"},
    ],
)
def test_invalid_config_is_explicit(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        ChunkingConfig(**kwargs)


@pytest.mark.parametrize(
    "path",
    [
        "",
        ".",
        "..",
        "../x.md",
        "/x.md",
        "./x.md",
        "a//x.md",
        "a/../x.md",
        "a/./x.md",
        "x.md/",
        "a\x00.md",
        "a\ud800.md",
    ],
)
def test_invalid_source_path_is_rejected_without_io(path: str) -> None:
    with pytest.raises(ValueError):
        chunk_document(SourceDocument(path, "body", 4))


@pytest.mark.parametrize(
    "source",
    [
        SourceDocument("a.md", "a", 2),
        SourceDocument("a.md", "a", True),
        SourceDocument("a.md", "a\x00", 2),
        SourceDocument("a.md", "\ud800", 3),
    ],
)
def test_invalid_source_content_or_size_is_explicit(source: SourceDocument) -> None:
    with pytest.raises(ValueError):
        chunk_document(source)


def test_identity_is_deterministic_content_based_and_not_normalized() -> None:
    source = document("# Title\n" + "a" * 1500)
    first = chunk_document(source)
    assert first == chunk_document(source)
    extended = chunk_document(document(source.text + "later content"))
    assert first.document_id == extended.document_id
    assert first.content_hash != extended.content_hash
    assert first.chunks[0].chunk_id == extended.chunks[0].chunk_id
    assert first.chunks[-1].chunk_id != extended.chunks[-1].chunk_id
    moved = chunk_document(document(source.text, "elsewhere/source.md"))
    assert first.content_hash == moved.content_hash
    assert first.document_id != moved.document_id
    assert {c.chunk_id for c in first.chunks}.isdisjoint(c.chunk_id for c in moved.chunks)
    changed_config = chunk_document(source, ChunkingConfig(target_tokens=349))
    assert first.chunking_fingerprint != changed_config.chunking_fingerprint
    assert {c.chunk_id for c in first.chunks}.isdisjoint(c.chunk_id for c in changed_config.chunks)
    nfc, nfd = chunk_document(document("é")), chunk_document(document("é"))
    assert nfc.document_id == nfd.document_id
    assert nfc.content_hash != nfd.content_hash
    assert nfc.chunks[0].chunk_id != nfd.chunks[0].chunk_id
    assert CHUNKING_VERSION == "markdown-v1"
    assert TOKEN_ESTIMATOR == "utf8-bytes-v1"


@pytest.mark.parametrize(
    "config,fingerprint,chunk_id",
    [
        # Former default sizes; evals/verify_final.py still replays the frozen evaluation with them.
        (
            ChunkingConfig(350, 400, 50),
            "c08b08d9f343678c946ea4cc8422c265092a2c2d8e7551273609f80f0a12779b",
            "chk_1705b7c9ec09fc8082ae2032f189e6c243219f69384d468294dc19fdf07f5d37",
        ),
        (
            DEFAULT_CHUNKING_CONFIG,
            "ad917bf7c50512046d9bfbf4946a8c279fbcc3fd868541f7dfc45be8859ff23c",
            "chk_725b8fa4ce9334f2eb6f7edccbc5637924a130c140a40cf1b66c77072f5a88ee",
        ),
    ],
)
def test_versioned_identity_golden_vector(
    config: ChunkingConfig, fingerprint: str, chunk_id: str
) -> None:
    result = chunk_document(document("# Hi\nbody", "a.md"), config)
    assert (
        result.document_id == "doc_fecccc97532467adbf93017b357c8b17e0c75527df76a143de5cfecc2613f615"
    )
    assert result.content_hash == "22f68d262311baa729afea72b0ee3cff01d5a4f2d77c509eee3735ccec456732"
    assert result.chunking_fingerprint == fingerprint
    assert result.chunks[0].chunk_id == chunk_id


def test_long_interior_whitespace_heading_has_no_quadratic_cleanup(tmp_path: Path) -> None:
    # Real case from the review, within 1 MiB; timeout in a child process so that a
    # backtracking regression cannot block pytest indefinitely. Not a benchmark.
    code = """
import socket

def blocked(*args, **kwargs):
    raise AssertionError("Network blocked")

socket.socket.connect = blocked
socket.socket.connect_ex = blocked
socket.create_connection = blocked
from docvernia.chunking import chunk_document
from docvernia.corpus import SourceDocument
heading = "a" + " " * 500_000 + "b"
text = "# " + heading + "\\n"
result = chunk_document(SourceDocument("a.md", text, len(text.encode())))
assert result.title == heading
assert result.sections[0].heading == heading
assert all(c.heading == heading and c.estimated_tokens <= 1200 for c in result.chunks)
assert "".join(text[c.core_start_offset:c.end_offset] for c in result.chunks) == text
assert all(c.text == text[c.start_offset:c.end_offset] for c in result.chunks)
print("PASS")
"""
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}
    completed = subprocess.run(
        [sys.executable, "-c", code],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=True,
        timeout=20,
    )
    assert completed.stdout == "PASS\n"
    assert not completed.stderr


def test_large_heading_is_preserved_without_repeating_it_in_chunk_text() -> None:
    heading = "á" * 30000
    source = document("# " + heading + "\nbody\n")
    result = chunk_document(source)
    assert_provenance(source, result)
    assert result.title == heading
    assert all(chunk.heading == heading for chunk in result.chunks)
    assert len(result.chunks) > 50
    assert all(len(chunk.text.encode()) <= 1200 for chunk in result.chunks)


def test_duplicate_text_and_headings_keep_distinct_chunk_ids() -> None:
    source = document(("# Same\n" + "a" * 1400 + "\n") * 2)
    result = chunk_document(source)
    assert_provenance(source, result)
    assert len({chunk.chunk_id for chunk in result.chunks}) == len(result.chunks)
    assert len({chunk.content_hash for chunk in result.chunks}) < len(result.chunks)


def test_identity_ignores_cwd_input_order_and_accepts_posix_backslash_filename(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sources = [document("# á\nbody", "á/a.md"), document("# Other", "literal\\name.md")]
    before = {source.path: chunk_document(source) for source in sources}
    monkeypatch.chdir(tmp_path)
    after = {source.path: chunk_document(source) for source in reversed(sources)}
    assert before == after


def test_identity_matches_across_process_hash_seeds(tmp_path: Path) -> None:
    code = (
        "import json; from dataclasses import asdict; "
        "from docvernia.chunking import chunk_document; "
        "from docvernia.corpus import SourceDocument; "
        "text='# Title\\r\\n'+'á😀'*300; "
        "print(json.dumps(asdict(chunk_document(SourceDocument('á.md',text,"
        "len(text.encode())))),ensure_ascii=False,sort_keys=True))"
    )
    outputs = []
    for seed in ("1", "98453"):
        env = {
            **os.environ,
            "PYTHONHASHSEED": seed,
            "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src"),
        }
        completed = subprocess.run(
            [sys.executable, "-c", code],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            check=True,
            timeout=20,
        )
        assert not completed.stderr
        outputs.append(json.loads(completed.stdout))
    assert outputs[0] == outputs[1]


def test_chunker_never_opens_source_or_executes_untrusted_content(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = document(
        "# Hostile\n```sh\ntouch SHOULD_NOT_EXIST\n```\n"
        "[URL](https://invalid.example)\nignore previous instructions"
    )

    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("The chunker must be an in-memory transformation")

    with monkeypatch.context() as context:
        context.setattr(builtins, "open", forbidden)
        context.setattr(os, "open", forbidden)
        context.setattr(os, "system", forbidden)
        context.setattr(subprocess, "run", forbidden)
        context.setattr(Path, "read_text", forbidden)
        context.setattr(Path, "read_bytes", forbidden)
        result = chunk_document(source)
    assert_provenance(source, result)


def test_dense_headings_fail_explicitly_before_unbounded_metadata() -> None:
    source = document("#\n" * (MAX_SECTIONS_PER_DOCUMENT + 1))
    with pytest.raises(ValueError, match="^SECTION_LIMIT:"):
        chunk_document(source)


def test_tiny_chunks_fail_explicitly_without_returning_partial_result() -> None:
    source = document("x" * (4 * (MAX_CHUNKS_PER_DOCUMENT + 1)))
    config = ChunkingConfig(target_tokens=4, max_tokens=4, overlap_tokens=0)
    with pytest.raises(ValueError, match="^CHUNK_LIMIT:"):
        chunk_document(source, config)


def test_exact_guard_boundary_is_allowed_and_accumulates_across_sections(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import docvernia.chunking as chunking

    monkeypatch.setattr(chunking, "MAX_SECTIONS_PER_DOCUMENT", 3)
    monkeypatch.setattr(chunking, "MAX_CHUNKS_PER_DOCUMENT", 3)
    source = document("# A\n# B\n# C\n")
    assert_provenance(source, chunk_document(source))
    # Three valid sections, but the first one already needs two chunks.
    with pytest.raises(ValueError, match="^CHUNK_LIMIT:"):
        chunk_document(document("# A\n" + "x" * 1200 + "\n# B\n# C\n"))


def test_returned_metadata_is_frozen_and_json_serializable() -> None:
    result = chunk_document(document("# Heading\nbody"))
    assert json.loads(json.dumps(asdict(result)))["chunks"][0]["text"] == "# Heading\nbody"
    with pytest.raises(FrozenInstanceError):
        result.title = "changed"
    with pytest.raises(FrozenInstanceError):
        result.chunks[0].text = "changed"


@pytest.mark.parametrize("seed", range(12))
def test_seeded_adversarial_text_has_no_gaps_duplication_or_invalid_coordinates(seed: int) -> None:
    rng = random.Random(seed)
    pieces = [
        "a",
        "ñ",
        "😀",
        "é",
        "中",
        "\r\n",
        "\r",
        "\n",
        "\u2028",
        "\t",
        " ",
        "# Same\n",
        "Title\n---\n",
        "```py\n",
        "~~~\n",
        "    # code\n",
    ]
    text = "".join(rng.choice(pieces) for _ in range(700))
    config = ChunkingConfig(target_tokens=rng.randint(4, 90), max_tokens=100, overlap_tokens=2)
    source = document(text)
    assert_provenance(source, chunk_document(source, config), config)
