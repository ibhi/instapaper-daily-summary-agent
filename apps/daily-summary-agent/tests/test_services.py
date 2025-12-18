from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from daily_summary_agent.services.email import EmailService
from daily_summary_agent.services.instapaper import InstapaperService
from daily_summary_agent.services.youtube import YouTubeService


@pytest.mark.asyncio
async def test_custom_youtube_service(mocker):
    # Mock youtube_transcript_api in the thread executor?
    # Since we use loop.run_in_executor, we mock the library function itself.
    with patch("src.services.youtube.YouTubeTranscriptApi") as mock_api:
        mock_api.get_transcript.return_value = [{"text": "Hello"}, {"text": "World"}]

        service = YouTubeService()
        transcript = await service.get_transcript("https://www.youtube.com/watch?v=12345")

        assert transcript == "Hello World"
        mock_api.get_transcript.assert_called_with("12345")


@pytest.mark.asyncio
async def test_email_service(mocker):
    with patch("aiosmtplib.send", new_callable=AsyncMock) as mock_send:
        service = EmailService()
        await service.send_daily_summary("Test Subject", "<h1>Test</h1>")

        mock_send.assert_called_once()


@pytest.mark.asyncio
async def test_instapaper_fetch(mocker):
    service = InstapaperService()

    # Mock auth exchange to set token
    service.access_token = "token"
    service.access_secret = "secret"

    # Mock httpx.AsyncClient.post
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        # Mock Response
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "bookmarks": [
                {
                    "bookmark_id": 123,
                    "title": "Test Article",
                    "url": "http://example.com",
                    "time": datetime.now(timezone.utc).timestamp(),
                }
            ]
        }
        mock_response.raise_for_status.return_value = None
        mock_post.return_value = mock_response

        items = await service.fetch_content_for_date(date.today())

        assert len(items) == 1
        assert items[0].title == "Test Article"
