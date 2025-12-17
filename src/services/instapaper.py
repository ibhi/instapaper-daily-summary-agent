import requests
from requests_oauthlib import OAuth1
from datetime import date, datetime, timezone
from typing import List, Dict, Any
import json
from ..interfaces import ContentSource
from ..models import ContentItem
from ..config import settings

class InstapaperService(ContentSource):
    BASE_URL = "https://www.instapaper.com/api/1"
    
    def __init__(self):
        # In a real app, we would persist the access token/secret after the first xAuth exchange.
        # For simplicity here, we re-authenticate or assume we can perform the exchange.
        # Ideally, settings should contain ACCESS_TOKEN and ACCESS_SECRET if already obtained.
        # But per requirements/env, we have username/password.
        self.access_token = None
        self.access_secret = None

    def _get_auth(self) -> OAuth1:
        if not self.access_token:
            self._authenticate()
        
        return OAuth1(
            settings.instapaper_consumer_key,
            client_secret=settings.instapaper_consumer_secret,
            resource_owner_key=self.access_token,
            resource_owner_secret=self.access_secret
        )

    def _authenticate(self):
        """
        Get access token using xAuth (Username/Password).
        """
        # Endpoint for xAuth
        url = f"{self.BASE_URL}/oauth/access_token"
        try:
            # First, we need an OAuth object just with consumer keys
            oauth = OAuth1(settings.instapaper_consumer_key, client_secret=settings.instapaper_consumer_secret)
            
            # xAuth parameters
            data = {
                'x_auth_username': settings.instapaper_username,
                'x_auth_password': settings.instapaper_password,
                'x_auth_mode': 'client_auth'
            }
            
            response = requests.post(url, data=data, auth=oauth)
            response.raise_for_status()
            
            # Response body is like: oauth_token=...&oauth_token_secret=...
            # requests-oauthlib parse_authorization_response concept, or manually parse
            from urllib.parse import parse_qs
            content = parse_qs(response.text)
            
            self.access_token = content.get('oauth_token', [''])[0]
            self.access_secret = content.get('oauth_token_secret', [''])[0]
            
            if not self.access_token or not self.access_secret:
                raise ValueError("Could not parse tokens from response")
                
        except Exception as e:
            print(f"Instapaper Auth Failed: {e}")
            raise

    def fetch_content_for_date(self, target_date: date) -> List[ContentItem]:
        try:
            auth = self._get_auth()
            url = f"{self.BASE_URL}/bookmarks/list"
            
            # Limit 500 should be enough for a day
            params = {'limit': 500}
            
            response = requests.post(url, data=params, auth=auth)
            response.raise_for_status()
            
            data = response.json()
            bookmarks = data.get('bookmarks', [])
            
            return self._filter_by_date(bookmarks, target_date)
            
        except Exception as e:
            print(f"Error fetching Instapaper content: {e}")
            return []

    def _filter_by_date(self, bookmarks: List[Dict[str, Any]], target_date: date) -> List[ContentItem]:
        results = []
        for b in bookmarks:
            if b.get('type') == 'error':
                continue
                
            timestamp = b.get('time')
            if not timestamp:
                continue
            
            # content.added_at
            added_at = datetime.fromtimestamp(timestamp, tz=timezone.utc)
            
            # Compare dates
            if added_at.date() == target_date:
                url = b.get('url', '')
                vid_source = 'youtube' if 'youtube.com' in url or 'youtu.be' in url else 'article'
                
                item = ContentItem(
                    id=str(b.get('bookmark_id')),
                    title=b.get('title', 'Untitled'),
                    url=url,
                    description=b.get('description'),
                    source_type=vid_source,
                    added_at=added_at,
                    # Basic logic: look for tags/folders if instapaper provides structure here
                    # Current API response 'bookmarks' list usually flat, folders referenced by 'folder_id'
                    # We skip complex folder mapping for now.
                    tags=[]
                )
                results.append(item)
        return results
