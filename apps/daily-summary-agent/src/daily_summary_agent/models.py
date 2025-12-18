from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class ContentItem(BaseModel):
    """
    Represents a single piece of content (article, video, etc.)
    """

    id: str
    title: str
    url: str
    description: Optional[str] = None
    source_type: str = "article"  # 'article', 'video', etc.
    content_text: Optional[str] = None  # Full text or transcript
    added_at: datetime
    tags: List[str] = Field(default_factory=list)


class GroupedContent(BaseModel):
    """
    A group of content items with a common theme or tag.
    """

    group_name: str
    items: List[ContentItem]
    summary: str  # High-level summary of this group


class DailySummary(BaseModel):
    """
    The final output structure for the daily digest.
    """

    date: datetime
    groups: List[GroupedContent]
    total_items: int
