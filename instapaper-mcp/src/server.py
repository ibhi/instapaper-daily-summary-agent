import os
import asyncio
import time
import json
from typing import Optional, List, Any, Dict
from mcp.server.fastmcp import FastMCP
from authlib.integrations.httpx_client import AsyncOAuth1Client
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Initialize FastMCP Server
mcp = FastMCP("instapaper-mcp")

# Allow foreign hosts (Docker networking)
mcp.settings.transport_security.allowed_hosts.append("*")
mcp.settings.transport_security.enable_dns_rebinding_protection = False

# Configuration
CONSUMER_KEY = os.getenv("INSTAPAPER_CONSUMER_KEY", "")
CONSUMER_SECRET = os.getenv("INSTAPAPER_CONSUMER_SECRET", "")
USERNAME = os.getenv("INSTAPAPER_USERNAME", "")
PASSWORD = os.getenv("INSTAPAPER_PASSWORD", "")
BASE_URL = "https://www.instapaper.com/api/1"

class InstapaperClient:
    def __init__(self):
        self.client: Optional[AsyncOAuth1Client] = None
        
    async def get_client(self) -> AsyncOAuth1Client:
        if self.client:
            return self.client
        
        temp_client = AsyncOAuth1Client(
            client_id=CONSUMER_KEY,
            client_secret=CONSUMER_SECRET,
            base_url=BASE_URL
        )
        
        try:
            # xAuth implementation to get token
            url = "https://www.instapaper.com/api/1/oauth/access_token"
            data = {
                "x_auth_username": USERNAME,
                "x_auth_password": PASSWORD,
                "x_auth_mode": "client_auth"
            }
            
            resp = await temp_client.post(url, data=data)
            resp.raise_for_status()
            token_data = dict(item.split("=") for item in resp.text.split("&"))
            
            oauth_token = token_data["oauth_token"]
            oauth_token_secret = token_data["oauth_token_secret"]
            
            self.client = AsyncOAuth1Client(
                client_id=CONSUMER_KEY,
                client_secret=CONSUMER_SECRET,
                token=oauth_token,
                token_secret=oauth_token_secret,
                base_url=BASE_URL
            )
            return self.client
            
        except Exception as e:
            await temp_client.aclose()
            raise RuntimeError(f"Failed to authenticate with Instapaper: {str(e)}")

    async def make_request(self, method: str, endpoint: str, data: Dict[str, Any] = None) -> Any:
        client = await self.get_client()
        if method.upper() == "POST":
            resp = await client.post(endpoint, data=data)
        else:
            resp = await client.get(endpoint, params=data)
        resp.raise_for_status()
        if "json" in resp.headers.get("content-type", "").lower():
            return resp.json()
        return resp.text

    async def list_bookmarks(self, folder: str = "unread", limit: int = 25, have: str = None) -> List[Dict[str, Any]]:
        params = {"folder_id": folder, "limit": limit}
        if have:
            params["have"] = have
        data = await self.make_request("POST", "/bookmarks/list", data=params)
        return [item for item in data if isinstance(item, dict) and item.get("type") == "bookmark"]

    async def add_bookmark(self, url: str, **kwargs) -> Dict[str, Any]:
        params = {}
        if not kwargs.get("is_private_from_source"):
            params["url"] = url
        params.update(kwargs)
        data = await self.make_request("POST", "/bookmarks/add", data=params)
        return data[0] if isinstance(data, list) and len(data) > 0 else data

    async def delete_bookmark(self, bookmark_id: int):
        await self.make_request("POST", "/bookmarks/delete", data={"bookmark_id": bookmark_id})

    async def star_bookmark(self, bookmark_id: int) -> Dict[str, Any]:
        data = await self.make_request("POST", "/bookmarks/star", data={"bookmark_id": bookmark_id})
        return data[0] if isinstance(data, list) and len(data) > 0 else data

    async def unstar_bookmark(self, bookmark_id: int) -> Dict[str, Any]:
        data = await self.make_request("POST", "/bookmarks/unstar", data={"bookmark_id": bookmark_id})
        return data[0] if isinstance(data, list) and len(data) > 0 else data

    async def archive_bookmark(self, bookmark_id: int) -> Dict[str, Any]:
        data = await self.make_request("POST", "/bookmarks/archive", data={"bookmark_id": bookmark_id})
        return data[0] if isinstance(data, list) and len(data) > 0 else data

    async def unarchive_bookmark(self, bookmark_id: int) -> Dict[str, Any]:
        data = await self.make_request("POST", "/bookmarks/unarchive", data={"bookmark_id": bookmark_id})
        return data[0] if isinstance(data, list) and len(data) > 0 else data

    async def move_bookmark(self, bookmark_id: int, folder_id: int) -> Dict[str, Any]:
        data = await self.make_request("POST", "/bookmarks/move", data={"bookmark_id": bookmark_id, "folder_id": folder_id})
        return data[0] if isinstance(data, list) and len(data) > 0 else data

    async def update_read_progress(self, bookmark_id: int, progress: float) -> Dict[str, Any]:
        params = {
            "bookmark_id": bookmark_id,
            "progress": progress,
            "progress_timestamp": int(time.time())
        }
        data = await self.make_request("POST", "/bookmarks/update_read_progress", data=params)
        return data[0] if isinstance(data, list) and len(data) > 0 else data

    async def get_text(self, bookmark_id: int) -> str:
        return await self.make_request("POST", "/bookmarks/get_text", data={"bookmark_id": bookmark_id})

    async def list_folders(self) -> List[Dict[str, Any]]:
        return await self.make_request("POST", "/folders/list")

    async def add_folder(self, title: str) -> Dict[str, Any]:
        data = await self.make_request("POST", "/folders/add", data={"title": title})
        return data[0] if isinstance(data, list) and len(data) > 0 else data

    async def delete_folder(self, folder_id: int):
        await self.make_request("POST", "/folders/delete", data={"folder_id": folder_id})

    async def reorder_folders(self, order: List[Dict[str, int]]) -> List[Dict[str, Any]]:
        order_str = ",".join(f"{item['folder_id']}:{item['position']}" for item in order)
        return await self.make_request("POST", "/folders/set_order", data={"order": order_str})

    async def get_highlights(self, bookmark_id: int) -> List[Dict[str, Any]]:
        return await self.make_request("POST", "/bookmarks/get_highlights", data={"bookmark_id": bookmark_id})

    async def add_highlight(self, bookmark_id: int, text: str, position: int = 0) -> Dict[str, Any]:
        data = await self.make_request("POST", "/highlights/create", data={"bookmark_id": bookmark_id, "text": text, "position": position})
        return data[0] if isinstance(data, list) and len(data) > 0 else data

    async def delete_highlight(self, highlight_id: int):
        await self.make_request("POST", "/highlights/delete", data={"highlight_id": highlight_id})

instapaper = InstapaperClient()

# ========== TOOLS - Discovery & Reading ==========

@mcp.tool()
async def list_bookmarks(folder: str = "unread", limit: int = 25, have: str = None) -> str:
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
            b for b in bookmarks 
            if q in b.get("title", "").lower() or q in b.get("url", "").lower() or q in b.get("description", "").lower()
        ]
        return json.dumps({"query": query, "results": len(results), "bookmarks": results}, indent=2)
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
        try: results[bid] = {"content": await instapaper.get_text(bid)}
        except Exception as e: results[bid] = {"error": str(e)}
    await asyncio.gather(*(fetch(bid) for bid in bookmark_ids))
    return json.dumps({"total": len(bookmark_ids), "results": results}, indent=2)

# ========== TOOLS - Quick Actions ==========

@mcp.tool()
async def add_bookmark(url: str, title: str = None, description: str = None, folder_id: int = None) -> str:
    """Save an article or web page to Instapaper."""
    try:
        params = {k: v for k, v in {"title": title, "description": description, "folder_id": folder_id}.items() if v is not None}
        bookmark = await instapaper.add_bookmark(url, **params)
        return json.dumps({"success": True, "bookmark": bookmark}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"

@mcp.tool()
async def add_private_bookmark(content: str, source_label: str, title: str = None, description: str = None, folder_id: int = None) -> str:
    """Save private content (e.g., email, notes) to Instapaper. Requires source_label."""
    try:
        params = {
            "content": content,
            "is_private_from_source": source_label,
            "title": title,
            "description": description,
            "folder_id": folder_id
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
        return json.dumps({"success": True, "bookmark": await instapaper.star_bookmark(bookmark_id)}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"

@mcp.tool()
async def unstar_bookmark(bookmark_id: int) -> str:
    """Remove the star from a bookmark."""
    try:
        return json.dumps({"success": True, "bookmark": await instapaper.unstar_bookmark(bookmark_id)}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"

@mcp.tool()
async def archive_bookmark(bookmark_id: int) -> str:
    """Move a bookmark to the archive."""
    try:
        return json.dumps({"success": True, "bookmark": await instapaper.archive_bookmark(bookmark_id)}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"

@mcp.tool()
async def unarchive_bookmark(bookmark_id: int) -> str:
    """Restore a bookmark from the archive."""
    try:
        return json.dumps({"success": True, "bookmark": await instapaper.unarchive_bookmark(bookmark_id)}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"

@mcp.tool()
async def delete_bookmark(bookmark_id: int) -> str:
    """Permanently remove a bookmark."""
    try:
        await instapaper.delete_bookmark(bookmark_id)
        return json.dumps({"success": True}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"

@mcp.tool()
async def move_bookmark(bookmark_id: int, folder_id: int) -> str:
    """Move a bookmark to a specific folder."""
    try:
        return json.dumps({"success": True, "bookmark": await instapaper.move_bookmark(bookmark_id, folder_id)}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"

@mcp.tool()
async def update_read_progress(bookmark_id: int, progress: float) -> str:
    """Update reading progress (0.0 to 1.0)."""
    try:
        return json.dumps({"success": True, "bookmark": await instapaper.update_read_progress(bookmark_id, progress)}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"

# ========== TOOLS - Bulk Operations ==========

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
    results = await _bulk_action(instapaper.move_bookmark, bookmark_ids, folder_id=folder_id)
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

# ========== TOOLS - Folder Management ==========

@mcp.tool()
async def list_folders() -> str:
    """List all custom folders."""
    try:
        return json.dumps({"folders": await instapaper.list_folders()}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"

@mcp.tool()
async def create_folder(title: str) -> str:
    """Create a new folder."""
    try:
        return json.dumps({"success": True, "folder": await instapaper.add_folder(title)}, indent=2)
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

# ========== TOOLS - Highlights ==========

@mcp.tool()
async def list_highlights(bookmark_id: int) -> str:
    """List highlights for an article."""
    try:
        return json.dumps({"highlights": await instapaper.get_highlights(bookmark_id)}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"

@mcp.tool()
async def add_highlight(bookmark_id: int, text: str, position: int = 0) -> str:
    """Add a highlight to an article."""
    try:
        return json.dumps({"success": True, "highlight": await instapaper.add_highlight(bookmark_id, text, position)}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"

@mcp.tool()
async def delete_highlight(highlight_id: int) -> str:
    """Delete a specific highlight."""
    try:
        await instapaper.delete_highlight(highlight_id)
        return json.dumps({"success": True}, indent=2)
    except Exception as e:
        return f"Error: {str(e)}"

if __name__ == "__main__":
    mcp.run()
