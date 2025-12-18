import json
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
    with patch("daily_summary_agent.services.youtube.YouTubeTranscriptApi") as mock_class:
        mock_instance = mock_class.return_value
        mock_instance.fetch.return_value = [MagicMock(text="Hello"), MagicMock(text="World")]

        service = YouTubeService()
        transcript = await service.get_transcript("https://www.youtube.com/watch?v=12345")

        assert transcript == "Hello World"
        mock_instance.fetch.assert_called_with("12345", languages=["en", "de"])


@pytest.mark.asyncio
async def test_email_service(mocker):
    with patch("aiosmtplib.send", new_callable=AsyncMock) as mock_send:
        service = EmailService()
        await service.send_daily_summary("Test Subject", "<h1>Test</h1>")

        mock_send.assert_called_once()


@pytest.mark.asyncio
async def test_instapaper_fetch(mocker):
    service = InstapaperService()

    # Mock sse_client
    mock_sse = mocker.patch("daily_summary_agent.services.instapaper.sse_client")
    mock_read = AsyncMock()
    mock_write = AsyncMock()
    # Handle the async context manager
    mock_sse.return_value.__aenter__.return_value = (mock_read, mock_write)

    # Mock ClientSession
    mock_session_class = mocker.patch("daily_summary_agent.services.instapaper.ClientSession")
    mock_session = AsyncMock()
    mock_session_class.return_value.__aenter__.return_value = mock_session
    mock_session.initialize = AsyncMock()

    # Mock call_tool
    mock_result = MagicMock()
    today = date.today()
    # Create UTC timestamp for today
    ts = datetime.combine(today, datetime.min.time()).replace(tzinfo=timezone.utc).timestamp()

    mock_content = MagicMock()
    mock_content.type = "text"
    mock_content.text = json.dumps(
        [
            {
                "bookmark_id": 123,
                "title": "Test Article",
                "url": "http://example.com",
                "time": ts,
            }
        ]
    )
    mock_result.content = [mock_content]
    mock_session.call_tool = AsyncMock(return_value=mock_result)

    items = await service.fetch_content_for_date(today)

    assert len(items) == 1
    assert items[0].title == "Test Article"
