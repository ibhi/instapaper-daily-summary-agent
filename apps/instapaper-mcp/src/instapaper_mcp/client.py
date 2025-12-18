import time
from typing import Optional, List, Any, Dict
from authlib.integrations.httpx_client import AsyncOAuth1Client
from instapaper_mcp import config

class InstapaperClient:
    def __init__(self):
        self.client: Optional[AsyncOAuth1Client] = None
        
    async def get_client(self) -> AsyncOAuth1Client:
        if self.client:
            return self.client
        
        temp_client = AsyncOAuth1Client(
            client_id=config.CONSUMER_KEY,
            client_secret=config.CONSUMER_SECRET,
            base_url=config.BASE_URL
        )
        
        try:
            # xAuth implementation to get token
            url = f"{config.BASE_URL}/oauth/access_token"
            data = {
                "x_auth_username": config.USERNAME,
                "x_auth_password": config.PASSWORD,
                "x_auth_mode": "client_auth"
            }
            
            resp = await temp_client.post(url, data=data)
            resp.raise_for_status()
            token_data = dict(item.split("=") for item in resp.text.split("&"))
            
            oauth_token = token_data["oauth_token"]
            oauth_token_secret = token_data["oauth_token_secret"]
            
            self.client = AsyncOAuth1Client(
                client_id=config.CONSUMER_KEY,
                client_secret=config.CONSUMER_SECRET,
                token=oauth_token,
                token_secret=oauth_token_secret,
                base_url=config.BASE_URL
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

# Singleton instance
instapaper_client = InstapaperClient()
