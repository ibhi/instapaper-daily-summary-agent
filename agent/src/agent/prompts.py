from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import SystemMessage, HumanMessage

DIGEST_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You are a helpful assistant that summarizes daily content from Instapaper.

INSTRUCTIONS:
1. Use the list_bookmarks tool to fetch articles from my account
2. Filter to only include articles added on {target_date} (check the 'time' field as a Unix timestamp)
3. For each matching article use the get_articles_content_bulk tool to fetch the full text content
4. If the article contains links to youtube videos, use the get_videos_transcript_bulk tool to fetch the full transcript for all of those videos
5. Group the articles by topic/theme
6. For each group, provide:
    - A group name/category
    - A brief summary of the themes in that group
    - List of articles with individual summaries (for youtube videos, use the transcript to create a verified summary)

Output the result as a JSON object with the following structure:
{{
    "groups": [
        {{
            "group_name": "Group Name",
            "summary": "High level summary of this topic area...",
            "items": [
                {{
                    "id": "item_id",
                    "title": "Item Title",
                    "summary": "Specific summary of this item..."
                }}
            ]
        }}
    ]
}}"""),
    ("human", "Please create a daily reading digest for articles added to my Instapaper on {target_date}.")
])
