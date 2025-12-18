from langchain_core.prompts import ChatPromptTemplate

SUMMARIZATION_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """You are a helpful assistant that summarizes daily content curated from Instapaper.
Your task is to take the provided list of articles (including their titles, text, 
and any YouTube transcripts) and create a well-organized daily digest.

INSTRUCTIONS:
1. Group the provided items by topic/theme.
2. For each group, provide:
    - A group name/category.
    - A brief summary with minimuum of 5 lines of the overarching themes in that group.
    - A list of individual items with specific summaries (also a minimum of 5 lines) 
      based on the provided text or transcripts.
3. If an item has a YouTube transcript, use that transcript to create a verified 
   and accurate summary of the video content.
4. Ensure the summaries are concise yet informative.

Output the result as a strictly valid JSON object with the following structure:
{{
    "groups": [
        {{
            "group_name": "Group Name",
            "summary": "High level summary of this topic area...",
            "items": [
                {{
                    "title": "Item Title",
                    "url": "Item URL",
                    "summary": "Specific summary of this item..."
                }}
            ]
        }}
    ]
}}""",
        ),
        (
            "human",
            (
                "Here is the content collected for {target_date}:\n\n"
                "{content_data}\n\n"
                "Please generate the structured daily digest."
            ),
        ),
    ]
)
