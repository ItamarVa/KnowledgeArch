from __future__ import annotations

import datetime as dt
import enum
import json
from typing import Any

from pydantic import BaseModel, Field


class ContentType(str, enum.Enum):
    URL = "url"
    IMAGE = "image"
    TEXT = "text"
    FORWARDED = "forwarded"


class SourcePlatform(str, enum.Enum):
    YOUTUBE = "youtube"
    INSTAGRAM = "instagram"
    FACEBOOK = "facebook"
    TWITTER = "twitter"
    LINKEDIN = "linkedin"
    TIKTOK = "tiktok"
    ARTICLE = "article"
    OTHER = "other"


class ItemStatus(str, enum.Enum):
    PENDING = "pending"
    EXTRACTED = "extracted"
    PROCESSED = "processed"
    FAILED = "failed"


class BatchStatus(str, enum.Enum):
    COLLECTING = "collecting"
    PROCESSING = "processing"
    DELIVERED = "delivered"


class Intent(str, enum.Enum):
    CONTENT = "content"
    COMMAND = "command"
    QUESTION = "question"


class KnowledgeItem(BaseModel):
    id: int | None = None
    telegram_message_id: int | None = None
    content_type: ContentType
    raw_content: str
    extracted_text: str = ""
    extracted_metadata: dict[str, Any] = Field(default_factory=dict)
    source_platform: SourcePlatform = SourcePlatform.OTHER
    status: ItemStatus = ItemStatus.PENDING
    created_at: dt.datetime = Field(default_factory=dt.datetime.utcnow)
    batch_id: int | None = None

    def metadata_json(self) -> str:
        return json.dumps(self.extracted_metadata, ensure_ascii=False)


class Batch(BaseModel):
    id: int | None = None
    start_date: dt.datetime
    end_date: dt.datetime | None = None
    status: BatchStatus = BatchStatus.COLLECTING
    digest_text: str = ""
    audio_path: str = ""
    created_at: dt.datetime = Field(default_factory=dt.datetime.utcnow)


class Conversation(BaseModel):
    id: int | None = None
    user_message: str
    bot_response: str = ""
    intent: Intent = Intent.CONTENT
    created_at: dt.datetime = Field(default_factory=dt.datetime.utcnow)
