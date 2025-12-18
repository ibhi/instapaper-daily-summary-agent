"""
Instapaper service using LangChain MCP Adapters.

This replaces the raw MCP client with the LangChain-compatible adapter pattern.
"""
import json
from datetime import date, datetime, timezone
from typing import List, Optional

from langchain_mcp_adapters.client import MultiServerMCPClient

from daily_summary_agent.interfaces import ContentSource
from daily_summary_agent.models import ContentItem


class InstapaperMCPService(ContentSource):
    """
    Instapaper content source using LangChain MCP Adapters.
    
    Uses MultiServerMCPClient for seamless integration with LangGraph agents.
    """
    
    def __init__(self, mcp_server_url: str = "http://instapaper-mcp:3000/sse"):
        self.mcp_server_url = mcp_server_url
        self._client: Optional[MultiServerMCPClient] = None
    
    def _get_client(self) -> MultiServerMCPClient:
        """Lazily create the MCP client."""
        if self._client is None:
            self._client = MultiServerMCPClient({
                "instapaper": {
                    "transport": "sse",
                    "url": self.mcp_server_url,
                }
            })
        return self._client
    
    async def get_tools(self):
        """
        Get LangChain-compatible tools from the MCP server.
        
        These tools can be directly used in LangGraph agents.
        """
        client = self._get_client()
        return await client.get_tools()
    
    async def fetch_content_for_date(self, target_date: date) -> List[ContentItem]:
        """
        Fetch content added on a specific date using the MCP list_bookmarks tool.
        """
        results = []
        try:
            client = self._get_client()
            tools = await client.get_tools()
            
            # Find the list_bookmarks tool
            list_bookmarks_tool = next(
                (t for t in tools if t.name == "list_bookmarks"), None
            )
            
            if not list_bookmarks_tool:
                print("list_bookmarks tool not found on MCP server")
                return []
            
            # Invoke the tool
            result = await list_bookmarks_tool.ainvoke({
                "folder": "unread",
                "limit": 100
            })
            
            # Parse result (JSON string)
            data = json.loads(result) if isinstance(result, str) else result
            bookmarks = data.get("bookmarks", []) if isinstance(data, dict) else data
            
            # Filter by date
            for b in bookmarks:
                timestamp = b.get("time")
                if not timestamp:
                    continue
                
                added_at = datetime.fromtimestamp(timestamp, tz=timezone.utc)
                if added_at.date() == target_date:
                    url = b.get("url", "")
                    source_type = "youtube" if "youtube.com" in url or "youtu.be" in url else "article"
                    
                    item = ContentItem(
                        id=str(b.get("bookmark_id")),
                        title=b.get("title", "Untitled"),
                        url=url,
                        description=b.get("description"),
                        source_type=source_type,
                        added_at=added_at,
                        tags=[],
                    )
                    results.append(item)
                    
        except Exception as e:
            print(f"Error fetching Instapaper content via MCP: {e}")
            import traceback
            traceback.print_exc()
            
        return results
    
    async def close(self):
        """Close the MCP client connection."""
        if self._client:
            # MultiServerMCPClient may have a close method
            if hasattr(self._client, "close"):
                await self._client.close()
            self._client = None
