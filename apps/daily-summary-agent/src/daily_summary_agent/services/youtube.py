import asyncio
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qs, urlparse

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import NoTranscriptFound, TranscriptsDisabled

from daily_summary_agent.interfaces import TranscriptService


class YouTubeService(TranscriptService):
    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=5)

    async def get_transcript(self, url: str) -> str:
        video_id = self._extract_video_id(url)
        if not video_id:
            return ""

        loop = asyncio.get_running_loop()
        try:
            print(f"Fetching transcript for {url}")
            # Run synchronous library code in thread pool
            def _fetch():
                # In version 1.2.3, YouTubeTranscriptApi requires instantiation and uses .fetch()
                api = YouTubeTranscriptApi()
                return api.fetch(video_id, languages=['en', 'de'])

            transcript_list = await loop.run_in_executor(self.executor, _fetch)
            full_text = " ".join([item.text for item in transcript_list])
            print(f"Transcript fetched successfully for {url} ({len(full_text)} chars)")
            return full_text
        except Exception as e:
            print(f"Could not fetch transcript for {url}: {type(e).__name__}: {e}")
            return ""

    def _extract_video_id(self, url: str) -> str:
        parsed = urlparse(url)
        if parsed.hostname == "youtu.be":
            return parsed.path[1:]
        if parsed.hostname in ("www.youtube.com", "youtube.com"):
            if parsed.path == "/watch":
                p = parse_qs(parsed.query)
                return p["v"][0]
            if parsed.path[:7] == "/embed/":
                return parsed.path.split("/")[2]
            if parsed.path[:3] == "/v/":
                return parsed.path.split("/")[2]
        return ""
