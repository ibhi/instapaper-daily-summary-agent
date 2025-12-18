import json
from instapaper_mcp.mcp_instance import mcp
from instapaper_mcp.client import instapaper_client as instapaper

# ========== RESOURCES ==========

@mcp.resource("instapaper://bookmarks/unread")
async def get_unread_bookmarks() -> str:
    """All unread articles in your Instapaper account"""
    bookmarks = await instapaper.list_bookmarks(folder="unread")
    return json.dumps(bookmarks, indent=2)

@mcp.resource("instapaper://bookmarks/archive")
async def get_archived_bookmarks() -> str:
    """All archived articles"""
    bookmarks = await instapaper.list_bookmarks(folder="archive")
    return json.dumps(bookmarks, indent=2)

@mcp.resource("instapaper://bookmarks/starred")
async def get_starred_bookmarks() -> str:
    """All starred articles"""
    bookmarks = await instapaper.list_bookmarks(folder="starred")
    return json.dumps(bookmarks, indent=2)

@mcp.resource("instapaper://folders")
async def get_all_folders() -> str:
    """List of all custom folders"""
    folders = await instapaper.list_folders()
    return json.dumps(folders, indent=2)

@mcp.resource("instapaper://folder/{folder_id}")
async def get_folder_bookmarks(folder_id: str) -> str:
    """Bookmarks from a specific folder"""
    bookmarks = await instapaper.list_bookmarks(folder=folder_id)
    return json.dumps(bookmarks, indent=2)

@mcp.resource("instapaper://article/{bookmark_id}")
async def get_article_text_resource(bookmark_id: int) -> str:
    """The complete text content of a single article"""
    return await instapaper.get_text(bookmark_id)
