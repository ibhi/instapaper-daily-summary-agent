import json
import asyncio
from typing import List
from instapaper_mcp.mcp_instance import mcp
from instapaper_mcp.client import instapaper_client as instapaper

# ========== TOOLS - Discovery & Reading ==========


@mcp.tool()
async def list_bookmarks(
    folder: str = "unread", limit: int = 25, have: str = None
) -> str:
    """
    List bookmarks from a specific folder or search results. Retrieve unread, archived, or starred articles.
    Primary way to browse your reading list. Supports folder_id, limit (1-500), and sync (have).
    """
    try:
        bookmarks = await instapaper.list_bookmarks(folder, limit, have)
        return json.dumps({"total": len(bookmarks), "bookmarks": bookmarks}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"


@mcp.tool()
async def search_bookmarks(query: str, folder: str = "unread", limit: int = 25) -> str:
    """Find bookmarks by searching through titles, URLs, and descriptions using client-side filtering."""
    try:
        bookmarks = await instapaper.list_bookmarks(folder, limit)
        q = query.lower()
        results = [
            b
            for b in bookmarks
            if q in b.get("title", "").lower()
            or q in b.get("url", "").lower()
            or q in b.get("description", "").lower()
        ]
        return json.dumps(
            {"query": query, "results": len(results), "bookmarks": results}, indent=2
        )
    except Exception as e:
        return f"Error: {str(e)}"


@mcp.tool()
async def get_article_content(bookmark_id: int) -> str:
    """Retrieve the complete text content of a single article as plain text."""
    try:
        return await instapaper.get_text(bookmark_id)
    except Exception as e:
        return f"Error: {str(e)}"


@mcp.tool()
async def get_articles_content_bulk(bookmark_ids: List[int]) -> str:
    """Fetch the complete text of multiple articles simultaneously."""
    results = {}

    async def fetch(bid):
        try:
            results[bid] = {"content": await instapaper.get_text(bid)}
        except Exception as e:
            results[bid] = {"error": str(e)}

    await asyncio.gather(*(fetch(bid) for bid in bookmark_ids))
    return json.dumps({"total": len(bookmark_ids), "results": results}, indent=2)


# ========== TOOLS - Quick Actions ==========


@mcp.tool()
async def add_bookmark(
    url: str, title: str = None, description: str = None, folder_id: int = None
) -> str:
    """Save an article or web page to Instapaper."""
    try:
        params = {
            k: v
            for k, v in {
                "title": title,
                "description": description,
                "folder_id": folder_id,
            }.items()
            if v is not None
        }
        bookmark = await instapaper.add_bookmark(url, **params)
        return json.dumps({"success": True, "bookmark": bookmark}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"


@mcp.tool()
async def add_private_bookmark(
    content: str,
    source_label: str,
    title: str = None,
    description: str = None,
    folder_id: int = None,
) -> str:
    """Save private content (e.g., email, notes) to Instapaper. Requires source_label."""
    try:
        params = {
            "content": content,
            "is_private_from_source": source_label,
            "title": title,
            "description": description,
            "folder_id": folder_id,
        }
        params = {k: v for k, v in params.items() if v is not None}
        bookmark = await instapaper.add_bookmark("", **params)
        return json.dumps({"success": True, "bookmark": bookmark}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"


@mcp.tool()
async def star_bookmark(bookmark_id: int) -> str:
    """Mark a bookmark as starred/important."""
    try:
        return json.dumps(
            {"success": True, "bookmark": await instapaper.star_bookmark(bookmark_id)},
            indent=2,
        )
    except Exception as e:
        return f"Error: {str(e)}"


@mcp.tool()
async def unstar_bookmark(bookmark_id: int) -> str:
    """Remove the star from a bookmark."""
    try:
        return json.dumps(
            {
                "success": True,
                "bookmark": await instapaper.unstar_bookmark(bookmark_id),
            },
            indent=2,
        )
    except Exception as e:
        return f"Error: {str(e)}"


@mcp.tool()
async def archive_bookmark(bookmark_id: int) -> str:
    """Move a bookmark to the archive."""
    try:
        return json.dumps(
            {
                "success": True,
                "bookmark": await instapaper.archive_bookmark(bookmark_id),
            },
            indent=2,
        )
    except Exception as e:
        return f"Error: {str(e)}"


@mcp.tool()
async def unarchive_bookmark(bookmark_id: int) -> str:
    """Restore a bookmark from the archive back to your unread list."""
    try:
        return json.dumps(
            {
                "success": True,
                "bookmark": await instapaper.unarchive_bookmark(bookmark_id),
            },
            indent=2,
        )
    except Exception as e:
        return f"Error: {str(e)}"


@mcp.tool()
async def delete_bookmark(bookmark_id: int) -> str:
    """Permanently remove a bookmark from Instapaper."""
    try:
        await instapaper.delete_bookmark(bookmark_id)
        return json.dumps({"success": True}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"


@mcp.tool()
async def move_bookmark(bookmark_id: int, folder_id: int) -> str:
    """Move a bookmark to a specific folder."""
    try:
        return json.dumps(
            {
                "success": True,
                "bookmark": await instapaper.move_bookmark(bookmark_id, folder_id),
            },
            indent=2,
        )
    except Exception as e:
        return f"Error: {str(e)}"


@mcp.tool()
async def update_read_progress(bookmark_id: int, progress: float) -> str:
    """Update reading progress (0.0 to 1.0)."""
    try:
        return json.dumps(
            {
                "success": True,
                "bookmark": await instapaper.update_read_progress(
                    bookmark_id, progress
                ),
            },
            indent=2,
        )
    except Exception as e:
        return f"Error: {str(e)}"


# ========== BULK TOOLS ==========


async def _bulk_action(action_func, ids, **kwargs):
    results = {}

    async def task(bid):
        try:
            await action_func(bid, **kwargs)
            results[bid] = {"success": True}
        except Exception as e:
            results[bid] = {"error": str(e)}

    await asyncio.gather(*(task(bid) for bid in ids))
    return results


@mcp.tool()
async def move_bookmarks_bulk(bookmark_ids: List[int], folder_id: int) -> str:
    """Batch move bookmarks to a folder."""
    results = await _bulk_action(
        instapaper.move_bookmark, bookmark_ids, folder_id=folder_id
    )
    return json.dumps({"total": len(bookmark_ids), "results": results}, indent=2)


@mcp.tool()
async def star_bookmarks_bulk(bookmark_ids: List[int]) -> str:
    """Batch star bookmarks."""
    results = await _bulk_action(instapaper.star_bookmark, bookmark_ids)
    return json.dumps({"total": len(bookmark_ids), "results": results}, indent=2)


@mcp.tool()
async def archive_bookmarks_bulk(bookmark_ids: List[int]) -> str:
    """Batch archive bookmarks."""
    results = await _bulk_action(instapaper.archive_bookmark, bookmark_ids)
    return json.dumps({"total": len(bookmark_ids), "results": results}, indent=2)


# ========== FOLDER MANAGEMENT ==========


@mcp.tool()
async def list_folders() -> str:
    """Retrieve all custom folders in your Instapaper account."""
    try:
        return json.dumps({"folders": await instapaper.list_folders()}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"


@mcp.tool()
async def create_folder(title: str) -> str:
    """Create a new folder."""
    try:
        return json.dumps(
            {"success": True, "folder": await instapaper.add_folder(title)}, indent=2
        )
    except Exception as e:
        return f"Error: {str(e)}"


@mcp.tool()
async def delete_folder(folder_id: int) -> str:
    """Delete a folder."""
    try:
        await instapaper.delete_folder(folder_id)
        return json.dumps({"success": True}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"


# ========== HIGHLIGHTS MANAGEMENT ==========


@mcp.tool()
async def list_highlights(bookmark_id: int) -> str:
    """Retrieve all highlights/excerpts saved from a specific article."""
    try:
        return json.dumps(
            {"highlights": await instapaper.get_highlights(bookmark_id)}, indent=2
        )
    except Exception as e:
        return f"Error: {str(e)}"


@mcp.tool()
async def add_highlight(bookmark_id: int, text: str, position: int = 0) -> str:
    """Add a highlight to an article."""
    try:
        return json.dumps(
            {
                "success": True,
                "highlight": await instapaper.add_highlight(
                    bookmark_id, text, position
                ),
            },
            indent=2,
        )
    except Exception as e:
        return f"Error: {str(e)}"


@mcp.tool()
async def delete_highlight(highlight_id: int) -> str:
    """Remove a specific highlight from an article."""
    try:
        await instapaper.delete_highlight(highlight_id)
        return json.dumps({"success": True}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"
