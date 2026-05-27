"""SQLite persistence for chat history. Single file, single-user."""

import json
import sqlite3
import time
from pathlib import Path
from typing import TypedDict

DB_PATH = Path("conversations.db")


class ChatRow(TypedDict):
    id: int
    question: str
    answer: str
    sources: list[str]
    created_at: int


def init_db() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            sources TEXT NOT NULL,
            created_at INTEGER NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def save_chat(question: str, answer: str, sources: list[str]) -> int:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.execute(
        "INSERT INTO chats (question, answer, sources, created_at) VALUES (?, ?, ?, ?)",
        (question, answer, json.dumps(sources), int(time.time())),
    )
    conn.commit()
    chat_id = cursor.lastrowid
    conn.close()
    assert chat_id is not None
    return chat_id


def list_chats(limit: int = 100) -> list[ChatRow]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT id, question, answer, sources, created_at FROM chats "
        "ORDER BY created_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()
    return [
        ChatRow(
            id=r["id"],
            question=r["question"],
            answer=r["answer"],
            sources=json.loads(r["sources"]),
            created_at=r["created_at"],
        )
        for r in rows
    ]


def get_chat(chat_id: int) -> ChatRow | None:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT id, question, answer, sources, created_at FROM chats WHERE id = ?",
        (chat_id,),
    ).fetchone()
    conn.close()
    if row is None:
        return None
    return ChatRow(
        id=row["id"],
        question=row["question"],
        answer=row["answer"],
        sources=json.loads(row["sources"]),
        created_at=row["created_at"],
    )


def delete_chat(chat_id: int) -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM chats WHERE id = ?", (chat_id,))
    conn.commit()
    conn.close()
