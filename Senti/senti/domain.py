from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class NewsDoc(BaseModel):
    doc_id: str
    source: str
    title: str
    body: str | None = None
    lang: str
    url: str = ""
    published_at: datetime | None = None
    published_precision: Literal["minute", "day", "unknown"] = "unknown"
    first_seen_at: datetime
    content_hash: str


class Target(BaseModel):
    id: str
    kind: Literal["equity", "power"]
    name: str
    ticker: str | None = None
    aliases: list[str] = []
    exclude: str | None = None
    operable: bool = True
    keywords: str | None = None
    region: str | None = None


class ScoreRequest(BaseModel):
    doc_id: str
    target_id: str
    target_name: str
    task: Literal["company", "power"]
    lang: str = "es"
    text: str


class ScoreResult(BaseModel):
    doc_id: str
    target_id: str
    status: Literal["ok", "failed"]
    direction: Literal[-1, 0, 1] | None = None
    relevance: int | None = None
    event: str | None = None
    seconds: float = 0.0
