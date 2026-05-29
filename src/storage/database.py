from __future__ import annotations

import datetime as dt
import json
from typing import Any

import aiosqlite
from loguru import logger

from src.config import DB_PATH
from src.storage.models import (
    Batch,
    BatchStatus,
    ContentType,
    Conversation,
    Intent,
    ItemStatus,
    KnowledgeItem,
    SourcePlatform,
)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_message_id INTEGER,
    content_type    TEXT NOT NULL,
    raw_content     TEXT NOT NULL,
    extracted_text  TEXT DEFAULT '',
    extracted_metadata TEXT DEFAULT '{}',
    source_platform TEXT DEFAULT 'other',
    status          TEXT DEFAULT 'pending',
    created_at      TEXT NOT NULL,
    batch_id        INTEGER REFERENCES batches(id)
);

CREATE TABLE IF NOT EXISTS batches (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    start_date  TEXT NOT NULL,
    end_date    TEXT,
    status      TEXT DEFAULT 'collecting',
    digest_text TEXT DEFAULT '',
    audio_path  TEXT DEFAULT '',
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS project_context (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    context_text TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS conversations (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_message  TEXT NOT NULL,
    bot_response  TEXT DEFAULT '',
    intent        TEXT DEFAULT 'content',
    created_at    TEXT NOT NULL
);
"""


class Database:
    def __init__(self) -> None:
        self._db_path = str(DB_PATH)
        self._conn: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        self._conn = await aiosqlite.connect(self._db_path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.executescript(_SCHEMA)
        await self._conn.commit()
        logger.info("Database initialized at {}", self._db_path)

    async def close(self) -> None:
        if self._conn:
            await self._conn.close()
            self._conn = None

    @property
    def conn(self) -> aiosqlite.Connection:
        assert self._conn is not None, "Database not connected"
        return self._conn

    # ── Items ──────────────────────────────────────────────

    async def insert_item(self, item: KnowledgeItem) -> int:
        cur = await self.conn.execute(
            """INSERT INTO items
               (telegram_message_id, content_type, raw_content, extracted_text,
                extracted_metadata, source_platform, status, created_at, batch_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                item.telegram_message_id,
                item.content_type.value,
                item.raw_content,
                item.extracted_text,
                item.metadata_json(),
                item.source_platform.value,
                item.status.value,
                item.created_at.isoformat(),
                item.batch_id,
            ),
        )
        await self.conn.commit()
        item.id = cur.lastrowid
        logger.debug("Inserted item id={}", item.id)
        return item.id  # type: ignore[return-value]

    async def update_item(
        self,
        item_id: int,
        *,
        extracted_text: str | None = None,
        extracted_metadata: dict[str, Any] | None = None,
        source_platform: SourcePlatform | None = None,
        status: ItemStatus | None = None,
        batch_id: int | None = None,
    ) -> None:
        parts: list[str] = []
        vals: list[Any] = []
        if extracted_text is not None:
            parts.append("extracted_text = ?")
            vals.append(extracted_text)
        if extracted_metadata is not None:
            parts.append("extracted_metadata = ?")
            vals.append(json.dumps(extracted_metadata, ensure_ascii=False))
        if source_platform is not None:
            parts.append("source_platform = ?")
            vals.append(source_platform.value)
        if status is not None:
            parts.append("status = ?")
            vals.append(status.value)
        if batch_id is not None:
            parts.append("batch_id = ?")
            vals.append(batch_id)
        if not parts:
            return
        vals.append(item_id)
        sql = f"UPDATE items SET {', '.join(parts)} WHERE id = ?"
        await self.conn.execute(sql, vals)
        await self.conn.commit()

    async def get_pending_items(self) -> list[KnowledgeItem]:
        return await self._get_items_by_status(ItemStatus.PENDING)

    async def get_extracted_items(self) -> list[KnowledgeItem]:
        return await self._get_items_by_status(ItemStatus.EXTRACTED)

    async def get_unprocessed_items(self) -> list[KnowledgeItem]:
        """Items that have been extracted but not yet included in a digest."""
        cur = await self.conn.execute(
            "SELECT * FROM items WHERE status IN ('extracted') AND batch_id IS NULL "
            "ORDER BY created_at",
        )
        rows = await cur.fetchall()
        return [self._row_to_item(r) for r in rows]

    async def get_items_by_batch(self, batch_id: int) -> list[KnowledgeItem]:
        cur = await self.conn.execute(
            "SELECT * FROM items WHERE batch_id = ? ORDER BY created_at",
            (batch_id,),
        )
        rows = await cur.fetchall()
        return [self._row_to_item(r) for r in rows]

    async def count_unprocessed(self) -> int:
        cur = await self.conn.execute(
            "SELECT COUNT(*) FROM items WHERE status IN ('pending','extracted') AND batch_id IS NULL",
        )
        row = await cur.fetchone()
        return row[0] if row else 0

    async def _get_items_by_status(self, status: ItemStatus) -> list[KnowledgeItem]:
        cur = await self.conn.execute(
            "SELECT * FROM items WHERE status = ? ORDER BY created_at",
            (status.value,),
        )
        rows = await cur.fetchall()
        return [self._row_to_item(r) for r in rows]

    @staticmethod
    def _row_to_item(row: aiosqlite.Row) -> KnowledgeItem:
        meta = row["extracted_metadata"]
        if isinstance(meta, str):
            meta = json.loads(meta) if meta else {}
        return KnowledgeItem(
            id=row["id"],
            telegram_message_id=row["telegram_message_id"],
            content_type=ContentType(row["content_type"]),
            raw_content=row["raw_content"],
            extracted_text=row["extracted_text"] or "",
            extracted_metadata=meta,
            source_platform=SourcePlatform(row["source_platform"]),
            status=ItemStatus(row["status"]),
            created_at=dt.datetime.fromisoformat(row["created_at"]),
            batch_id=row["batch_id"],
        )

    # ── Batches ────────────────────────────────────────────

    async def create_batch(self) -> int:
        now = dt.datetime.utcnow().isoformat()
        cur = await self.conn.execute(
            "INSERT INTO batches (start_date, status, created_at) VALUES (?, 'collecting', ?)",
            (now, now),
        )
        await self.conn.commit()
        batch_id = cur.lastrowid
        logger.info("Created batch id={}", batch_id)
        return batch_id  # type: ignore[return-value]

    async def update_batch(
        self,
        batch_id: int,
        *,
        status: BatchStatus | None = None,
        digest_text: str | None = None,
        audio_path: str | None = None,
        end_date: dt.datetime | None = None,
    ) -> None:
        parts: list[str] = []
        vals: list[Any] = []
        if status is not None:
            parts.append("status = ?")
            vals.append(status.value)
        if digest_text is not None:
            parts.append("digest_text = ?")
            vals.append(digest_text)
        if audio_path is not None:
            parts.append("audio_path = ?")
            vals.append(audio_path)
        if end_date is not None:
            parts.append("end_date = ?")
            vals.append(end_date.isoformat())
        if not parts:
            return
        vals.append(batch_id)
        await self.conn.execute(
            f"UPDATE batches SET {', '.join(parts)} WHERE id = ?", vals
        )
        await self.conn.commit()

    async def get_last_delivered_batch(self) -> Batch | None:
        cur = await self.conn.execute(
            "SELECT * FROM batches WHERE status = 'delivered' ORDER BY created_at DESC LIMIT 1",
        )
        row = await cur.fetchone()
        if not row:
            return None
        return Batch(
            id=row["id"],
            start_date=dt.datetime.fromisoformat(row["start_date"]),
            end_date=dt.datetime.fromisoformat(row["end_date"]) if row["end_date"] else None,
            status=BatchStatus(row["status"]),
            digest_text=row["digest_text"] or "",
            audio_path=row["audio_path"] or "",
            created_at=dt.datetime.fromisoformat(row["created_at"]),
        )

    # ── Conversations ─────────────────────────────────────

    async def log_conversation(
        self, user_message: str, bot_response: str, intent: Intent
    ) -> None:
        now = dt.datetime.utcnow().isoformat()
        await self.conn.execute(
            "INSERT INTO conversations (user_message, bot_response, intent, created_at) "
            "VALUES (?, ?, ?, ?)",
            (user_message, bot_response, intent.value, now),
        )
        await self.conn.commit()

    # ── Project Context ───────────────────────────────────

    async def get_project_context(self) -> str:
        cur = await self.conn.execute(
            "SELECT context_text FROM project_context ORDER BY updated_at DESC LIMIT 1"
        )
        row = await cur.fetchone()
        return row["context_text"] if row else ""

    async def set_project_context(self, text: str) -> None:
        now = dt.datetime.utcnow().isoformat()
        await self.conn.execute("DELETE FROM project_context")
        await self.conn.execute(
            "INSERT INTO project_context (context_text, updated_at) VALUES (?, ?)",
            (text, now),
        )
        await self.conn.commit()


db = Database()
