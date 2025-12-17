from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import TranscriptsDisabled, NoTranscriptFound
from urllib.parse import urlparse, parse_qs
from ..interfaces import TranscriptService

class YouTubeService(TranscriptService):
    def get_transcript(self, url: str) -> str:
        video_id = self._extract_video_id(url)
        if not video_id:
            return ""

        try:
            transcript_list = YouTubeTranscriptApi.get_transcript(video_id)
            # Combine text parts
            full_text = " ".join([item['text'] for item in transcript_list])
            return full_text
        except (TranscriptsDisabled, NoTranscriptFound, Exception) as e:
            # Log warning in real app
            print(f"Could not fetch transcript for {url}: {e}")
            return ""

    def _extract_video_id(self, url: str) -> str:
        """
        Extracts video ID from a YouTube URL.
        """
        parsed = urlparse(url)
        if parsed.hostname == 'youtu.be':
            return parsed.path[1:]
        if parsed.hostname in ('www.youtube.com', 'youtube.com'):
            if parsed.path == '/watch':
                p = parse_qs(parsed.query)
                return p['v'][0]
            if parsed.path[:7] == '/embed/':
                return parsed.path.split('/')[2]
            if parsed.path[:3] == '/v/':
                return parsed.path.split('/')[2]
        return ""
