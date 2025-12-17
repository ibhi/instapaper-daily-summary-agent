import pytest
from unittest.mock import AsyncMock, patch
from instapaper_mcp.server import list_bookmarks, get_article_content

@pytest.mark.asyncio
async def test_list_bookmarks():
    mock_data = [{"type": "bookmark", "bookmark_id": 123, "title": "Test Article"}]
    
    with patch("instapaper_mcp.server.instapaper.get_bookmarks", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_data
        
        result = await list_bookmarks(folder="unread", limit=10)
        
        assert "Test Article" in result
        mock_get.assert_called_once_with("unread", 10)

@pytest.mark.asyncio
async def test_get_article_content():
    mock_text = "This is the article content."
    
    with patch("instapaper_mcp.server.instapaper.get_text", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_text
        
        result = await get_article_content(bookmark_id=123)
        
        assert result == mock_text
        mock_get.assert_called_once_with(123)
