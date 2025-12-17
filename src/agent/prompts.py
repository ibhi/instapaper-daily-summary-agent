from langchain_core.prompts import ChatPromptTemplate

DIGEST_PROMPT = ChatPromptTemplate.from_template("""
You are a helpful assistant that summarizes daily content.
Here is a list of content items (articles and videos) added yesterday:

{content_context}

Please organize these items into logical groups (e.g., "AI News", "Coding Tutorials", "General News", etc.).
For each group, provide a high-level summary of the themes and then list the items with a brief 1-sentence summary for each.
If a video transcript is provided, use it to create a verified summary.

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
}}
""")
