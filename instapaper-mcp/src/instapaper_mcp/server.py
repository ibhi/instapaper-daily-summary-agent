import os
import asyncio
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

# Validation moved to client usage to allow importing without env vars


class InstapaperClient:
    def __init__(self):
        self.client: Optional[AsyncOAuth1Client] = None
        
    async def get_client(self) -> AsyncOAuth1Client:
        if self.client:
            return self.client
        
        # Instapaper uses xAuth which is basically OAuth1 but exchanging username/pass for token
        # However, AsyncOAuth1Client expects standard flow.
        # We need to manually get the access token first using xAuth endpoint if we don't store it.
        # For simplicity, we'll assume we do the xAuth dance once at startup or on first request.
        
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
            # We use the client to post, but we need to sign this? 
            # Actually instapaper /oauth/access_token needs signed request with consumer keys.
            # AsyncOAuth1Client handles signature if we init with client_id/secret.
            
            resp = await temp_client.post(url, data=data)
            resp.raise_for_status()
            token_data = dict(item.split("=") for item in resp.text.split("&"))
            
            oauth_token = token_data["oauth_token"]
            oauth_token_secret = token_data["oauth_token_secret"]
            
            # Now recreate client with full credentials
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

    async def get_bookmarks(self, folder: str = "unread", limit: int = 25, have: str = None) -> List[Dict[str, Any]]:
        client = await self.get_client()
        params = {"folder_id": folder, "limit": limit}
        if have:
            params["have"] = have
            
        resp = await client.post("/bookmarks/list", data=params) # Instapaper API uses POST for list
        resp.raise_for_status()
        data = resp.json()
        # Filter to return only bookmarks (type='bookmark') as the API returns meta+user+bookmarks
        return [item for item in data if item.get("type") == "bookmark"]

    async def list_folders(self) -> List[Dict[str, Any]]:
        client = await self.get_client()
        resp = await client.post("/folders/list")
        resp.raise_for_status()
        return resp.json()

    async def get_text(self, bookmark_id: int) -> str:
        client = await self.get_client()
        # The /bookmarks/get_text endpoint returns the text content
        resp = await client.post("/bookmarks/get_text", data={"bookmark_id": bookmark_id})
        resp.raise_for_status()
        return resp.text

    async def get_highlights(self, bookmark_id: int) -> List[Dict[str, Any]]:
        client = await self.get_client()
        resp = await client.post("/bookmarks/get_highlights", data={"bookmark_id": bookmark_id})
        resp.raise_for_status()
        return resp.json()

instapaper = InstapaperClient()

@mcp.tool()
async def list_bookmarks(folder: str = "unread", limit: int = 25) -> str:
    """
    List bookmarks from a specific folder. 
    Retrieve unread, archived, or starred articles.
    
    Args:
        folder: Folder to list from: "unread" (default), "archive", "starred", or a folder_id
        limit: Maximum number of bookmarks to return (1-500, default 25)
    """
    try:
        bookmarks = await instapaper.get_bookmarks(folder, limit)
        import json
        return json.dumps(bookmarks, indent=2)
    except Exception as e:
        return f"Error fetching bookmarks: {str(e)}"

@mcp.tool()
async def list_folders() -> str:
    """
    Retrieve all folders in your Instapaper account.
    Returns folder names, IDs, and positions.
    """
    try:
        folders = await instapaper.list_folders()
        import json
        return json.dumps(folders, indent=2)
    except Exception as e:
        return f"Error fetching folders: {str(e)}"

@mcp.tool()
async def get_article_content(bookmark_id: int) -> str:
    """
    Retrieve the complete text content of a single article.
    
    Args:
        bookmark_id: ID of the bookmark to fetch content for
    """
    try:
        content = await instapaper.get_text(bookmark_id)
        return content
    except Exception as e:
        return f"Error fetching article content: {str(e)}"

@mcp.tool()
async def list_highlights(bookmark_id: int) -> str:
    """
    Retrieve all highlights/excerpts saved from a specific article.
    
    Args:
        bookmark_id: ID of the bookmark
    """
    try:
        highlights = await instapaper.get_highlights(bookmark_id)
        import json
        return json.dumps(highlights, indent=2)
    except Exception as e:
        return f"Error fetching highlights: {str(e)}"

