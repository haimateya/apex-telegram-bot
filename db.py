"""
SQLite conversation history.
Stores the last N message turns per user for Claude context.
"""

import json
import os
import aiosqlite
from datetime import datetime

DB_PATH = os.getenv("DATABASE_PATH", "/data/apex.db")
MAX_HISTORY = 20  # messages (10 exchanges)


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.commit()


async def load_history(user_id: int) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT role, content FROM (
                SELECT role, content, created_at
                FROM conversations
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT ?
            ) ORDER BY created_at ASC
            """,
            (user_id, MAX_HISTORY),
        ) as cursor:
            rows = await cursor.fetchall()
    return [{"role": row[0], "content": json.loads(row[1])} for row in rows]


async def save_turn(user_id: int, role: str, content):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO conversations (user_id, role, content) VALUES (?, ?, ?)",
            (user_id, role, json.dumps(content)),
        )
        await db.commit()


async def clear_history(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM conversations WHERE user_id = ?", (user_id,))
        await db.commit()
