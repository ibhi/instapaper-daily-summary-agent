from abc import ABC, abstractmethod
from datetime import datetime, date
from typing import List
from .models import ContentItem

class ContentSource(ABC):
    @abstractmethod
    def fetch_content_for_date(self, target_date: date) -> List[ContentItem]:
        """Fetch content added on a specific date."""
        pass

class TranscriptService(ABC):
    @abstractmethod
    def get_transcript(self, url: str) -> str:
        """Fetch transcript for a given URL (if applicable)."""
        pass

class NotificationService(ABC):
    @abstractmethod
    def send_daily_summary(self, subject: str, content_html: str) -> None:
        """Send the formatted daily summary."""
        pass
