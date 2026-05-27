from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from wiki_rag import db
from wiki_rag.rag import VectorStoreNotInitializedError, answer

app = FastAPI(title="wiki-rag")
db.init_db()

_STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=_STATIC_DIR), name="static")


class QueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class QueryResponse(BaseModel):
    id: int
    answer: str
    sources: list[str]


class HistoryItem(BaseModel):
    id: int
    question: str
    answer: str
    sources: list[str]
    created_at: int


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(_STATIC_DIR / "index.html")


@app.post("/query", response_model=QueryResponse)
async def query(req: QueryRequest) -> QueryResponse:
    try:
        text, sources, _ = await answer(req.question)
    except VectorStoreNotInitializedError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    chat_id = db.save_chat(req.question, text, sources)
    return QueryResponse(id=chat_id, answer=text, sources=sources)


@app.get("/history", response_model=list[HistoryItem])
async def history() -> list[HistoryItem]:
    return [HistoryItem(**row) for row in db.list_chats()]


@app.get("/history/{chat_id}", response_model=HistoryItem)
async def history_one(chat_id: int) -> HistoryItem:
    row = db.get_chat(chat_id)
    if row is None:
        raise HTTPException(status_code=404, detail="chat not found")
    return HistoryItem(**row)


@app.delete("/history/{chat_id}", status_code=204)
async def history_delete(chat_id: int) -> None:
    db.delete_chat(chat_id)
