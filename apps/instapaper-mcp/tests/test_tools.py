import pytest
import json
from unittest.mock import AsyncMock, patch
from instapaper_mcp.tools import list_bookmarks, search_bookmarks, add_bookmark

@pytest.mark.asyncio
async def test_list_bookmarks_success():
    with patch("instapaper_mcp.tools.instapaper") as mock:
        mock.list_bookmarks = AsyncMock(return_value=[{"bookmark_id": 1, "title": "Test"}])
        
        result = await list_bookmarks(folder="unread")
        data = json.loads(result)
        
        assert data["total"] == 1
        assert data["bookmarks"][0]["bookmark_id"] == 1
        mock.list_bookmarks.assert_called_once_with("unread", 25, None)

@pytest.mark.asyncio
async def test_search_bookmarks_filtering():
    with patch("instapaper_mcp.tools.instapaper") as mock:
        mock.list_bookmarks = AsyncMock(return_value=[
            {"title": "Python news", "url": "http://py.test", "description": ""},
            {"title": "JS news", "url": "http://js.test", "description": ""}
        ])
        
        result = await search_bookmarks(query="python")
        data = json.loads(result)
        
        assert data["results"] == 1
        assert data["bookmarks"][0]["title"] == "Python news"

@pytest.mark.asyncio
async def test_add_bookmark():
    with patch("instapaper_mcp.tools.instapaper") as mock:
        mock.add_bookmark = AsyncMock(return_value={"bookmark_id": 123})
        
        result = await add_bookmark(url="http://example.com", title="Example")
        data = json.loads(result)
        
        assert data["success"] is True
        assert data["bookmark"]["bookmark_id"] == 123
        mock.add_bookmark.assert_called_once_with("http://example.com", title="Example")
