from typing import List, Dict, Any
import json
from langgraph.graph import StateGraph, END
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage
from langchain_core.output_parsers import JsonOutputParser

from ..interfaces import ContentSource, TranscriptService, NotificationService
from ..models import ContentItem, GroupedContent, DailySummary
from ..config import settings
from .state import AgentState
from .prompts import DIGEST_PROMPT

class DailySummaryAgent:
    def __init__(
        self,
        content_source: ContentSource,
        transcript_service: TranscriptService,
        notification_service: NotificationService,
        llm: ChatOllama,
        checkpointer: Any = None
    ):
        self.content_source = content_source
        self.transcript_service = transcript_service
        self.notification_service = notification_service
        self.llm = llm
        self.checkpointer = checkpointer
        
        # Build graph
        self.graph = self._build_graph()

    def _build_graph(self):
        workflow = StateGraph(AgentState)

        workflow.add_node("fetch_content", self.fetch_content)
        workflow.add_node("enrich_content", self.enrich_content)
        workflow.add_node("generate_digest", self.generate_digest)
        workflow.add_node("send_email", self.send_email)

        workflow.set_entry_point("fetch_content")
        
        workflow.add_edge("fetch_content", "enrich_content")
        workflow.add_edge("enrich_content", "generate_digest")
        workflow.add_edge("generate_digest", "send_email")
        workflow.add_edge("send_email", END)

        return workflow.compile(checkpointer=self.checkpointer)

    def fetch_content(self, state: AgentState) -> Dict[str, Any]:
        """Fetch content for the target date."""
        target_date = state["target_date"]
        print(f"Fetching content for {target_date}...")
        items = self.content_source.fetch_content_for_date(target_date)
        return {"content_items": items}

    def enrich_content(self, state: AgentState) -> Dict[str, Any]:
        """Fetch transcripts for videos."""
        items = state["content_items"]
        enriched_items = []
        
        for item in items:
            if item.source_type == "video" or "youtube" in item.url:
                print(f"Fetching transcript for {item.url}...")
                transcript = self.transcript_service.get_transcript(item.url)
                if transcript:
                    item.content_text = transcript
                    # If description is empty, use start of transcript
                    if not item.description:
                        item.description = transcript[:200] + "..."
            enriched_items.append(item)
            
        return {"content_items": enriched_items}

    def generate_digest(self, state: AgentState) -> Dict[str, Any]:
        """Group and summarize content using LLM."""
        items = state["content_items"]
        if not items:
            return {
                "grouped_summaries": [],
                "email_body": "No content found for yesterday.",
                "email_subject": f"Daily Summary: 0 Items"
            }

        # Prepare context for LLM
        context_str = ""
        for i, item in enumerate(items):
            context_str += f"Item {i+1}:\n"
            context_str += f"ID: {item.id}\n"
            context_str += f"Title: {item.title}\n"
            context_str += f"URL: {item.url}\n"
            context_str += f"Type: {item.source_type}\n"
            context_str += f"Description/Content: {item.content_text or item.description}\n"
            context_str += "---\n"

        chain = DIGEST_PROMPT | self.llm | JsonOutputParser()
        
        try:
            print("Invoking LLM for summarization...")
            result = chain.invoke({"content_context": context_str})
            
            # Result validation/parsing logic could go here
            groups_data = result.get("groups", [])
            
            # Convert to internal model if needed, or just use dicts for email formatting
            # Formatting Email HTML
            html_body = f"<h1>Daily Summary for {state['target_date']}</h1>"
            
            for group in groups_data:
                group_name = group.get("group_name", "Uncategorized")
                group_summary = group.get("summary", "")
                group_items = group.get("items", [])
                
                html_body += f"<h2>{group_name}</h2>"
                html_body += f"<p><em>{group_summary}</em></p>"
                html_body += "<ul>"
                for g_item in group_items:
                    # Find original URL if possible or just use what LLM returned if it preserved it
                    # The LLM prompt asks to output item_id, so we can map back if needed.
                    # For simplicty, assuming LLM returns title and summary.
                    # We can lookup URL by ID from state if we want perfect accuracy
                    
                    item_id = g_item.get("id")
                    # items lookup
                    original_item = next((x for x in items if x.id == item_id), None)
                    url = original_item.url if original_item else "#"
                    
                    html_body += f"<li><strong><a href='{url}'>{g_item.get('title')}</a></strong>: {g_item.get('summary')}</li>"
                html_body += "</ul>"
                
            return {
                "grouped_summaries": groups_data, # Keeping raw dict for now or model
                "email_body": html_body,
                "email_subject": f"Daily Summary: {len(items)} Items - {state['target_date']}"
            }
            
        except Exception as e:
            print(f"LLM Summarization failed: {e}")
            # Fallback
            return {
                "email_body": f"<h1>Error generating summary</h1><p>{e}</p>",
                "email_subject": "Daily Summary: Error"
            }

    def send_email(self, state: AgentState) -> Dict[str, Any]:
        """Send the email."""
        subject = state["email_subject"]
        body = state["email_body"]
        
        print(f"Sending email: {subject}")
        self.notification_service.send_daily_summary(subject, body)
        
        return {}
