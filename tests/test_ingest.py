"""Tests for the ingest pipeline's deterministic parts (loader + splitter)."""

from pathlib import Path

from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter


def test_glob_does_not_recurse_into_subdirs(tmp_path: Path) -> None:
    """`glob="*.md"` (not `**/*.md`) skips nested journal-style folders."""
    (tmp_path / "top.md").write_text("# top level note", encoding="utf-8")
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "nested.md").write_text("# nested journal entry", encoding="utf-8")

    loader = DirectoryLoader(str(tmp_path), glob="*.md", loader_cls=TextLoader)
    docs = loader.load()

    assert len(docs) == 1
    assert "top level note" in docs[0].page_content


def test_splitter_produces_multiple_chunks_for_long_doc(tmp_path: Path) -> None:
    """`RecursiveCharacterTextSplitter` honors chunk_size; large input becomes many chunks."""
    body = "paragraph that says one thing.\n\n" * 200
    (tmp_path / "long.md").write_text(body, encoding="utf-8")

    loader = DirectoryLoader(str(tmp_path), glob="*.md", loader_cls=TextLoader)
    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    chunks = splitter.split_documents(loader.load())

    assert len(chunks) > 1
    for chunk in chunks:
        assert len(chunk.page_content) <= 500 + 50  # bounded by chunk_size + overlap slack
