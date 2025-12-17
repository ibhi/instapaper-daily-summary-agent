import pytest
import json
from unittest.mock import AsyncMock, patch
from instapaper_mcp.resources import get_unread_bookmarks, get_article_text_resource

@pytest.mark.asyncio
async def test_get_unread_bookmarks_resource():
    with patch("instapaper_mcp.resources.instapaper") as mock:
        mock.list_bookmarks = AsyncMock(return_value=[{"id": 1}])
        
        result = await get_unread_bookmarks()
        data = json.loads(result)
        
        assert len(data) == 1
        assert data[0]["id"] == 1

@pytest.mark.asyncio
async def test_get_article_text_resource():
    with patch("instapaper_mcp.resources.instapaper") as mock:
        mock.get_text = AsyncMock(return_value="Content")
        
        result = await get_article_text_resource(bookmark_id=123)
        assert result == "Content"
        mock.get_text.assert_called_once_with(123)
