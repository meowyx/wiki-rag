"""Route tests for the FastAPI app."""

from collections.abc import Awaitable, Callable

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def stub_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> Callable[[Callable[[str], Awaitable[tuple[str, list[str], list[str]]]]], None]:
    """Replace wiki_rag.main.answer with a caller-supplied stub."""

    def apply(fake: Callable[[str], Awaitable[tuple[str, list[str], list[str]]]]) -> None:
        monkeypatch.setattr("wiki_rag.main.answer", fake)

    return apply


def test_query_returns_answer_and_sources(
    client: TestClient,
    stub_answer: Callable[[Callable[[str], Awaitable[tuple[str, list[str], list[str]]]]], None],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake(question: str) -> tuple[str, list[str], list[str]]:
        assert question == "what is ownership?"
        return ("stub answer", ["rust 8.md", "rust 9.md"], ["chunk1", "chunk2"])

    # Stub the SQLite write so tests don't touch a real DB file.
    monkeypatch.setattr("wiki_rag.main.db.save_chat", lambda q, a, s: 42)
    stub_answer(fake)

    res = client.post("/query", json={"question": "what is ownership?"})

    assert res.status_code == 200
    assert res.json() == {
        "id": 42,
        "answer": "stub answer",
        "sources": ["rust 8.md", "rust 9.md"],
    }


def test_query_rejects_empty_question(client: TestClient) -> None:
    res = client.post("/query", json={"question": ""})
    assert res.status_code == 422


def test_query_rejects_oversized_question(client: TestClient) -> None:
    res = client.post("/query", json={"question": "x" * 2001})
    assert res.status_code == 422


def test_index_returns_html(client: TestClient) -> None:
    res = client.get("/")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/html")
    assert "<title>wiki-rag</title>" in res.text


def test_static_assets_served(client: TestClient) -> None:
    css = client.get("/static/style.css")
    js = client.get("/static/app.js")
    assert css.status_code == 200
    assert js.status_code == 200


def test_query_returns_503_when_vector_store_missing(
    client: TestClient,
    stub_answer: Callable[[Callable[[str], Awaitable[tuple[str, list[str], list[str]]]]], None],
) -> None:
    from wiki_rag.rag import VectorStoreNotInitializedError

    async def fake(question: str) -> tuple[str, list[str], list[str]]:
        raise VectorStoreNotInitializedError("vector store not found at chroma_db")

    stub_answer(fake)

    res = client.post("/query", json={"question": "anything"})
    assert res.status_code == 503
    assert "vector store" in res.json()["detail"]
