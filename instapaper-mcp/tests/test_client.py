import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from instapaper_mcp.client import InstapaperClient

@pytest.mark.asyncio
async def test_client_make_request_get():
    client = InstapaperClient()
    mock_resp = MagicMock()
    mock_resp.headers = {"content-type": "application/json"}
    mock_resp.json.return_value = {"status": "ok"}
    
    with patch("instapaper_mcp.client.AsyncOAuth1Client") as mock_oauth:
        # Mock get_client internal logic
        mock_instance = mock_oauth.return_value
        mock_instance.post = AsyncMock(return_value=MagicMock(text="oauth_token=t&oauth_token_secret=s", status_code=200))
        mock_instance.get = AsyncMock(return_value=mock_resp)
        
        # We need to bypass get_client for simplicity or mock the xAuth flow
        client.client = mock_instance
        
        result = await client.make_request("GET", "/test")
        assert result == {"status": "ok"}
        mock_instance.get.assert_called_once_with("/test", params=None)

@pytest.mark.asyncio
async def test_client_list_bookmarks():
    client = InstapaperClient()
    client.make_request = AsyncMock(return_value=[
        {"type": "bookmark", "bookmark_id": 1},
        {"type": "meta", "data": "xxx"}
    ])
    
    bookmarks = await client.list_bookmarks()
    assert len(bookmarks) == 1
    assert bookmarks[0]["bookmark_id"] == 1
