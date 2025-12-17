import base64
import hashlib
import hmac
import time
import urllib.parse
import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List

import httpx

from ..config import settings
from ..interfaces import ContentSource
from ..models import ContentItem


class InstapaperService(ContentSource):
    BASE_URL = "https://www.instapaper.com/api/1"

    def __init__(self):
        self.access_token = None
        self.access_secret = None

    def _generate_nonce(self):
        return str(uuid.uuid4()).replace("-", "")

    def _generate_timestamp(self):
        return str(int(time.time()))

    def _sign_request(self, method: str, url: str, params: Dict[str, str], token: str = None, token_secret: str = None):
        """
        Manually implement OAuth1 signing for httpx since httpx-oauth/oauthlib integration is verbose.
        We'll use standard HMAC-SHA1.
        """
        # 1. Collect parameters
        all_params = params.copy()
        all_params["oauth_consumer_key"] = settings.instapaper_consumer_key
        all_params["oauth_nonce"] = self._generate_nonce()
        all_params["oauth_signature_method"] = "HMAC-SHA1"
        all_params["oauth_timestamp"] = self._generate_timestamp()
        all_params["oauth_version"] = "1.0"
        if token:
            all_params["oauth_token"] = token

        # 2. Normalize parameters
        sorted_params = sorted(all_params.items())
        normalized_params = urllib.parse.urlencode(sorted_params)

        # 3. Base String
        base_string = "&".join(
            [method.upper(), urllib.parse.quote(url, safe=""), urllib.parse.quote(normalized_params, safe="")]
        )

        # 4. Signing Key
        consumer_secret = urllib.parse.quote(settings.instapaper_consumer_secret, safe="")
        token_secret = urllib.parse.quote(token_secret, safe="") if token_secret else ""
        signing_key = f"{consumer_secret}&{token_secret}"

        # 5. Signature
        hashed = hmac.new(signing_key.encode("utf-8"), base_string.encode("utf-8"), hashlib.sha1)
        signature = base64.b64encode(hashed.digest()).decode("utf-8")

        all_params["oauth_signature"] = signature
        return all_params

    async def _authenticate(self):
        """
        Get access token using xAuth (Username/Password) asynchronously.
        """
        url = f"{self.BASE_URL}/oauth/access_token"

        params = {
            "x_auth_username": settings.instapaper_username,
            "x_auth_password": settings.instapaper_password,
            "x_auth_mode": "client_auth",
        }

        # Sign with consumer key only
        signed_params = self._sign_request("POST", url, params)

        async with httpx.AsyncClient() as client:
            try:
                # Instapaper expects params in body for POST? or query?
                # xAuth usually POST body. OAuth params usually Authorization header OR body.
                # Instapaper supports body.
                response = await client.post(url, data=signed_params)
                response.raise_for_status()

                content = urllib.parse.parse_qs(response.text)
                self.access_token = content.get("oauth_token", [""])[0]
                self.access_secret = content.get("oauth_token_secret", [""])[0]

                if not self.access_token:
                    raise ValueError("Could not parse tokens")

            except Exception as e:
                print(f"Instapaper Auth Failed: {e}")
                raise

    async def fetch_content_for_date(self, target_date: date) -> List[ContentItem]:
        try:
            if not self.access_token:
                await self._authenticate()

            url = f"{self.BASE_URL}/bookmarks/list"
            params = {"limit": "500"}

            signed_params = self._sign_request("POST", url, params, self.access_token, self.access_secret)

            async with httpx.AsyncClient() as client:
                response = await client.post(url, data=signed_params)
                response.raise_for_status()
                data = response.json()
                
                # Instapaper /bookmarks/list returns a list of objects.
                # The first object is usually 'user' or 'meta'.
                if isinstance(data, list):
                    bookmarks = [b for b in data if b.get('type') == 'bookmark']
                elif isinstance(data, dict):
                     # Fallback if structure changes or is error
                    bookmarks = data.get("bookmarks", [])
                else:
                    bookmarks = []

                return self._filter_by_date(bookmarks, target_date)

        except Exception as e:
            print(f"Error fetching Instapaper content: {e}")
            return []

    def _filter_by_date(self, bookmarks: List[Dict[str, Any]], target_date: date) -> List[ContentItem]:
        results = []
        for b in bookmarks:
            if b.get("type") == "error":
                continue
            timestamp = b.get("time")
            if not timestamp:
                continue
            added_at = datetime.fromtimestamp(timestamp, tz=timezone.utc)
            if added_at.date() == target_date:
                url = b.get("url", "")
                vid_source = "youtube" if "youtube.com" in url or "youtu.be" in url else "article"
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
        return results
