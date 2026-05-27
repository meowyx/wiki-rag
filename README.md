# wiki-rag

This is a mini wiki RAG (Retrieval-Augmented Generation) system that allows you to ask questions about a folder of notes (Markdown, PDFs, HTML, source files, whatever) and get answers with citations.

Currently it's set to use a folder on my obsidian vault, but you can point it to anything.
It can be configured to use any folder of notes, regardless of their format.

Some use case I can think of are talking to your own notes, for documentation/QA (product docs, internal wikis, or API references) purpose, general knowledge base for any organization, for research papers, customers support pipelines or any other type of note.

I'm using my own obsidian vault's as the note source folder. I took a bunch of rust learning notes and it's what I used to train the model.

---

![Architecture](diagram.png)

## Example

Open `http://localhost:8000` for the web UI: a textarea to ask questions, answers rendered as markdown with inline citations, and a ChatGPT-style sidebar on the left listing past conversations.

Past conversations are saved locally to `conversations.db` (SQLite, gitignored). Clicking one in the sidebar re-displays the answer instantly with no LLM call. New chat clears the form.

Under the hood it's a single API call:

```
POST /query  { "question": "what are the three rules of ownership in rust?" }

{
  "answer": "1. Each value has a variable called its owner. 2. There can only be
             one owner at a time. 3. When the owner goes out of scope, the value
             is dropped [rust 8 - ownership OBRM.md].",
  "sources": ["rust 8 - ownership OBRM.md", "rust 9 - ownership.md"]
}
```

Swagger UI at `/docs` if you want to poke at the API directly.

## How it works

**Once, when you ingest:**

- Walk the folder, read each file
- Split into ~1000-character chunks
- Ask OpenAI to embed each chunk (cached in Redis, so re-runs skip the API)
- Write everything to a local Chroma file
- Each chunk keeps its file path as metadata; this is how citations work later

**Then for every question:**

- Embed the question
- Ask Chroma for the 4 closest chunks by vector similarity
- Build a prompt: those chunks + the question + "cite filenames inline"
- Send to `gpt-4o-mini`
- Return the answer text + the list of filenames the chunks came from
- LangFuse logs the LLM call with tokens, latency, and cost

## What it's not for

RAG is "look up relevant chunks, then answer from them." It breaks when the question doesn't fit that shape.

The biggest failure mode is asking about something that isn't in the folder you pointed it at. If the answer isn't in there, the model either says "I don't know" (the system prompt tells it to, and usually it does) or it confidently makes something up. Switching to a smarter model doesn't help. The fix is always adding the right document, not picking a bigger LLM.

It's also wrong for questions that need analysis across all your data, not retrieval from a few chunks. "Compare the revenue trends of these 50 companies and rank them" is a database query, not a RAG one. RAG hands the model maybe 4 chunks of text; if the answer requires aggregating across hundreds of documents, the model never sees enough to compute it.

Two smaller caveats. Ingest is a snapshot, so if your files change you have to re-ingest before the new content is searchable. And no system prompt fully stops an adversarial user from talking the model into something off-topic; RAG narrows the attack surface but doesn't close it.

## Stack

Python 3.13 (via uv), FastAPI + Pydantic v2, LangChain 1.x, Chroma (local file), Redis 7, SQLite (stdlib, for chat history), OpenAI `gpt-4o-mini` + `text-embedding-3-small`, LangFuse Cloud, Ragas. Type-check with basedpyright, lint with Ruff.

## Quickstart


```bash
git clone https://github.com/meowyx/wiki-rag && cd wiki-rag
uv sync

cp .env.example .env
# fill in: OPENAI_API_KEY, LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY,
# LANGFUSE_BASE_URL, REDIS_URL, VAULT_CORPUS_PATH

docker compose up -d

uv run python -m wiki_rag.ingest
uv run uvicorn wiki_rag.main:app
```

Open http://localhost:8000.

Here's how it works:

![wiki-rag demo](wiki-rag.gif)


## Day to day

Once the initial setup is done, the loop is:

Start the server:

```bash
uv run uvicorn wiki_rag.main:app --reload
```

Open **http://localhost:8000** in your browser. Ask things.

When you add or edit notes in the folder, re-ingest:

```bash
uv run python -m wiki_rag.ingest
```

You don't need to restart the server - it reads `chroma_db/` fresh on each query. Re-ingest itself is cheap because Redis caches the embedding for each chunk: only new or edited chunks call OpenAI, everything else is a cache hit.

## Eval

```bash
uv run python -m wiki_rag.eval
```

Loads `eval/golden.jsonl` (5 questions I know the answer to), runs the RAG pipeline on each, scores with Ragas. Latest numbers on `gpt-4o-mini` with `k=4`:

- Faithfulness: **0.95 to 1.00**. Varies between runs because Ragas grades faithfulness with an LLM.
- Answer relevancy: **~0.90**. Stable (embedding-based, not LLM-graded).

Per-question breakdown lands in `eval/results.json`.

## Decisions worth knowing about

**Wipe-and-rebuild on re-ingest.** `Chroma.from_documents` appends, so without `rmtree` you double up on every run. Destructive default matches the mental model.

**Embedding cache in Redis, not a response cache.** Hashes input text → Redis key → cached vector. Cold ingest about 15s + 100 OpenAI calls; warm about 1s + 0 calls. A semantic response cache (`RedisSemanticCache`) would be the more interesting Redis story but needs Redis Stack and real query traffic to tune the similarity threshold. v2.

**Eval runs concurrently.** `asyncio.gather` over the golden set instead of awaiting one at a time. Cuts wall time roughly k-fold without changing the architecture.

## Missing for prod

- Auth on `/query` (bearer token or a gateway in front)
- Rate limiting (`slowapi` or proxy-level)
- pgvector or a managed vector store instead of a local Chroma file
- Streaming responses so the UI fills in as tokens arrive
- BLAKE2 cache key encoder instead of SHA-1. Triggers a one-time cache flush and re-ingest; not worth the churn for a personal vault.


## License

MIT. See [LICENSE](LICENSE).
