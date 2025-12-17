import pytest
from unittest.mock import MagicMock, patch
from src.services.youtube import YouTubeService
from src.services.email import EmailService
from src.services.instapaper import InstapaperService
from src.models import ContentItem
from datetime import date, datetime, timezone

def test_custom_youtube_service(mocker):
    # Mock youtube_transcript_api
    with patch("src.services.youtube.YouTubeTranscriptApi") as mock_api:
        mock_api.get_transcript.return_value = [{'text': 'Hello'}, {'text': 'World'}]
        
        service = YouTubeService()
        transcript = service.get_transcript("https://www.youtube.com/watch?v=12345")
        
        assert transcript == "Hello World"
        mock_api.get_transcript.assert_called_with("12345")

def test_email_service(mocker):
    with patch("smtplib.SMTP") as mock_smtp:
        mock_server = MagicMock()
        mock_smtp.return_value.__enter__.return_value = mock_server
        
        service = EmailService()
        service.send_daily_summary("Test Subject", "<h1>Test</h1>")
        
        mock_server.sendmail.assert_called_once()

def test_instapaper_service_filter():
    service = InstapaperService()
    
    # Create dummy data
    today = date.today()
    ts = datetime.now(timezone.utc).timestamp()
    
    bookmarks = [
        {'bookmark_id': 1, 'title': 'A', 'url': 'http://a.com', 'time': ts},
        {'bookmark_id': 2, 'title': 'B', 'url': 'http://b.com', 'time': 0}, # Old
    ]
    
    # Mock _get_auth and requests (handled in fetch, but here we test filter logic directly if possible)
    # Since _filter_by_date is internal but we want to test logic, we can expose or just test fetch with mocks.
    pass

def test_instapaper_fetch(mocker):
    service = InstapaperService()
    
    # Mock auth exchange to set token
    service.access_token = "token"
    service.access_secret = "secret"
    
    with patch("src.services.instapaper.requests.post") as mock_post:
        # Mock Response
        mock_response = MagicMock()
        mock_response.json.return_value = {
            'bookmarks': [
                {'bookmark_id': 123, 'title': 'Test Article', 'url': 'http://example.com', 'time': datetime.now(timezone.utc).timestamp()}
            ]
        }
        mock_post.return_value = mock_response
        
        items = service.fetch_content_for_date(date.today())
        
        assert len(items) == 1
        assert items[0].title == "Test Article"
