import asyncio
from datetime import date, datetime, timezone
from typing import List, Optional

import httpx
from mcp.client.sse import sse_client
from mcp.client.session import ClientSession

from daily_summary_agent.config import settings
from daily_summary_agent.interfaces import ContentSource
from daily_summary_agent.models import ContentItem


class InstapaperService(ContentSource):
    def __init__(self):
        # We assume the MCP server is available at this URL
        # In docker-compose, the service name is 'instapaper-mcp' and port is 3000
        self.mcp_server_url = "http://instapaper-mcp:3000/sse"

    async def fetch_content_for_date(self, target_date: date) -> List[ContentItem]:
        results = []
        try:
            # Connect to MCP server
            async with sse_client(self.mcp_server_url) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    
                    # Call list_bookmarks tool
                    # We want unread bookmarks usually, or we can fetch all and filter.
                    # list_bookmarks supports limit. Let's fetch unread first.
                    # The user prompt implied "read bookmarks and contents".
                    # Let's try fetching unread bookmarks.
                    
                    # Check available tools first (optional, but good for verification)
                    # For now, directly call list_bookmarks
                    
                    result = await session.call_tool(
                        "list_bookmarks",
                        arguments={"folder": "unread", "limit": 100}
                    )
                    
                    # Parse result
                    # The tool returns content list with text JSON
                    if not result.content:
                        return []
                        
                    text_content = next((c.text for c in result.content if c.type == "text"), "{}")
                    import json
                    bookmarks = json.loads(text_content)
                    if not isinstance(bookmarks, list):
                        # Fallback if structure changes or is wrapped
                        if isinstance(bookmarks, dict):
                            bookmarks = bookmarks.get("bookmarks", [])
                        else:
                            bookmarks = []

                    
                    # Filter by date
                    for b in bookmarks:
                        timestamp = b.get("time")
                        if not timestamp:
                            continue
                        
                        added_at = datetime.fromtimestamp(timestamp, tz=timezone.utc)
                        if added_at.date() == target_date:
                            url = b.get("url", "")
                            vid_source = "youtube" if "youtube.com" in url or "youtu.be" in url else "article"
                            
                            # If we want full content, we might need to call get_article_content
                            # But ContentItem usually just needs metadata + description.
                            # The MCP list_bookmarks provides title, description, etc.
                            
                            item = ContentItem(
                                id=str(b.get("bookmark_id")),
                                title=b.get("title", "Untitled"),
                                url=url,
                                description=b.get("description"),
                                source_type=vid_source,
                                added_at=added_at,
                                tags=[],
                            )
                            results.append(item)
                            
        except Exception as e:
            print(f"Error fetching Instapaper content via MCP: {e}")
            
        return results

