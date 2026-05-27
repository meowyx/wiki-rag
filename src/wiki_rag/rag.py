"""Retrieve from Chroma, generate with ChatOpenAI."""

from functools import lru_cache
from pathlib import Path

from langchain_chroma import Chroma
from langchain_classic.embeddings import CacheBackedEmbeddings
from langchain_community.storage import RedisStore
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langfuse import Langfuse
from langfuse.langchain import CallbackHandler

from wiki_rag.config import settings
from wiki_rag.ingest import CHROMA_DIR, COLLECTION_NAME

SYSTEM_PROMPT = (
    "You are a precise assistant answering questions about Rust based only on "
    "the provided context. If the context does not contain the answer, say so "
    "plainly. Cite source filenames inline like [filename.md]."
)

PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT),
        ("human", "Context:\n{context}\n\nQuestion: {question}"),
    ]
)


@lru_cache(maxsize=1)
def _vectorstore() -> Chroma:
    underlying = OpenAIEmbeddings(
        model="text-embedding-3-small",
        api_key=settings.openai_api_key,
    )
    store = RedisStore(redis_url=settings.redis_url, namespace="wiki-rag")
    embeddings = CacheBackedEmbeddings.from_bytes_store(
        underlying_embeddings=underlying,
        document_embedding_cache=store,
        namespace=underlying.model,
    )
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=str(CHROMA_DIR),
    )


@lru_cache(maxsize=1)
def _llm() -> ChatOpenAI:
    return ChatOpenAI(model="gpt-4o-mini", api_key=settings.openai_api_key)


@lru_cache(maxsize=1)
def _langfuse_handler() -> CallbackHandler:
    _ = Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        host=settings.langfuse_base_url,
    )
    return CallbackHandler()


def _format_context(docs: list[Document]) -> str:
    return "\n\n---\n\n".join(
        f"[{Path(doc.metadata.get('source', 'unknown')).name}]\n{doc.page_content}"
        for doc in docs
    )


class VectorStoreNotInitializedError(RuntimeError):
    """Raised when chroma_db/ is missing; the user needs to run ingest first."""


async def answer(question: str, k: int = 4) -> tuple[str, list[str], list[str]]:
    if not CHROMA_DIR.exists():
        raise VectorStoreNotInitializedError(
            f"vector store not found at {CHROMA_DIR}; "
            "run `uv run python -m wiki_rag.ingest` first"
        )
    docs = await _vectorstore().asimilarity_search(question, k=k)
    sources = list(
        dict.fromkeys(
            Path(doc.metadata.get("source", "unknown")).name for doc in docs
        )
    )
    contexts = [doc.page_content for doc in docs]
    chain = PROMPT | _llm()
    response = await chain.ainvoke(
        {"context": _format_context(docs), "question": question},
        config={"callbacks": [_langfuse_handler()]},
    )
    return str(response.content), sources, contexts
