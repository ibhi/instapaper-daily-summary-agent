"""
Daily Summary Agent using LangGraph with a deterministic flow.

This agent explicitly fetches content, filters by date, processes transcripts,
and finally use the LLM for summarization.
"""
import asyncio
import json
import operator
from datetime import date, datetime
from typing import Annotated, Any, Dict, List, Optional, Sequence

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_ollama import ChatOllama
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict

from daily_summary_agent.interfaces import NotificationService, TranscriptService
from daily_summary_agent.agent.prompts import SUMMARIZATION_PROMPT

class AgentState(TypedDict):
    """Deterministic state for the summary agent."""
    target_date: date
    # Optional history tracking
    messages: Annotated[Sequence[BaseMessage], add_messages]
    # raw_items: list of bookmarks from Instapaper
    raw_items: List[Dict[str, Any]]
    # processed_items: articles with full text and transcripts
    processed_items: List[Dict[str, Any]]
    # structured_digest: the JSON output from the LLM
    structured_digest: Dict[str, Any]
    email_subject: str
    email_body: str


class DailySummaryAgent:
    """
    A deterministic LangGraph agent for generating daily content summaries.
    """
    
    def __init__(
        self,
        mcp_server_url: str = "http://instapaper-mcp:3000/sse",
        transcript_service: Optional[TranscriptService] = None,
        notification_service: Optional[NotificationService] = None,
        llm: Optional[ChatOllama] = None,
        checkpointer: Any = None,
    ):
        self.mcp_server_url = mcp_server_url
        self.transcript_service = transcript_service
        self.notification_service = notification_service
        self.llm = llm
        self.checkpointer = checkpointer
        self._mcp_client: Optional[MultiServerMCPClient] = None
        self._tools: Optional[List[BaseTool]] = None
        self._graph = None

    def _get_mcp_client(self) -> MultiServerMCPClient:
        """Lazily create the MCP client."""
        if self._mcp_client is None:
            self._mcp_client = MultiServerMCPClient({
                "instapaper": {
                    "transport": "sse",
                    "url": self.mcp_server_url,
                }
            })
        return self._mcp_client

    async def get_tools(self) -> List[BaseTool]:
        """Get LangChain-compatible tools from the MCP server with retry logic."""
        if self._tools is None:
            max_retries = 5
            retry_delay = 2
            
            for attempt in range(max_retries):
                try:
                    client = self._get_mcp_client()
                    self._tools = await client.get_tools()
                    print(f"Successfully connected to MCP server, found {len(self._tools)} tools")
                    break
                except Exception as e:
                    if attempt < max_retries - 1:
                        print(f"MCP connection attempt {attempt + 1} failed: {e}. Retrying in {retry_delay}s...")
                        await asyncio.sleep(retry_delay)
                        retry_delay *= 2  # Exponential backoff
                        self._mcp_client = None  # Reset client for retry
                    else:
                        print(f"Failed to connect to MCP server after {max_retries} attempts")
                        raise
        return self._tools

    async def _get_tool(self, tool_name: str) -> BaseTool:
        """Helper to get a specific tool by name from the MCP server."""
        tools = await self.get_tools()
        for t in tools:
            if t.name == tool_name:
                return t
        raise ValueError(f"Tool {tool_name} not found on MCP server")

    async def _get_videos_transcript_bulk_impl(self, urls: List[str]) -> List[str]:
        if self.transcript_service is None:
            return ["Transcript service not available"] * len(urls)
        tasks = [self.transcript_service.get_transcript(url) for url in urls]
        return await asyncio.gather(*tasks)

    async def build_graph(self):
        """Build the deterministic LangGraph workflow."""
        print("Building deterministic graph...", flush=True)
        
        async def fetch_bookmarks(state: AgentState) -> Dict[str, Any]:
            """Fetch unread bookmarks and filter by date."""
            target_date = state["target_date"]
            print(f"Fetching bookmarks for {target_date}...", flush=True)
            
            list_tool = await self._get_tool("list_bookmarks")
            result = await list_tool.ainvoke({"limit": 100})
            
            # MCP tools might return a list of content blocks
            json_text = ""
            if isinstance(result, list) and len(result) > 0 and isinstance(result[0], dict):
                json_text = result[0].get("text", "")
            elif isinstance(result, str):
                json_text = result
                
            try:
                data = json.loads(json_text) if json_text else {}
                bookmarks = data.get("bookmarks", [])
            except Exception as e:
                print(f"Error parsing bookmarks JSON: {e}", flush=True)
                print(f"Raw result snippet: {str(result)[:500]}", flush=True)
                bookmarks = []
            
            # Filter by date using Unix timestamps (Instapaper uses epoch)
            target_ts = datetime.combine(target_date, datetime.min.time()).timestamp()
            next_day_ts = target_ts + 86400
            
            print(f"Filtering {len(bookmarks)} bookmarks between {target_ts} and {next_day_ts}...", flush=True)
            filtered = []
            for b in bookmarks:
                try:
                    b_time = float(b.get("time", 0))
                    if target_ts <= b_time < next_day_ts:
                        filtered.append(b)
                except (ValueError, TypeError):
                    continue
            
            print(f"Found {len(filtered)} bookmarks for {target_date}.", flush=True)
            return {"raw_items": filtered}

        async def fetch_content_and_transcripts(state: AgentState) -> Dict[str, Any]:
            """Fetch full text and transcripts for the filtered bookmarks."""
            raw_items = state.get("raw_items", [])
            if not raw_items:
                return {"processed_items": []}
            
            print(f"Fetching content and transcripts for {len(raw_items)} items...", flush=True)
            
            # 1. Fetch full text content using MCP tool
            content_tool = await self._get_tool("get_articles_content_bulk")
            # MCP tool expects List[int]
            try:
                bookmark_ids = [int(item["bookmark_id"]) for item in raw_items]
            except (ValueError, TypeError) as e:
                print(f"Error converting bookmark IDs to int: {e}", flush=True)
                bookmark_ids = []
            
            contents_results = {}
            if bookmark_ids:
                try:
                    content_result = await content_tool.ainvoke({"bookmark_ids": bookmark_ids})
                    # Handle MCP result format
                    json_text = ""
                    if isinstance(content_result, list) and len(content_result) > 0 and isinstance(content_result[0], dict):
                        json_text = content_result[0].get("text", "")
                    elif isinstance(content_result, str):
                        json_text = content_result
                    
                    parsed_data = json.loads(json_text) if json_text else {}
                    contents_results = parsed_data.get("results", {})
                    print(f"Fetched content for {len(contents_results)} items.", flush=True)
                except Exception as e:
                    print(f"Error fetching content: {e}", flush=True)
                    print(f"Content result snippet: {str(content_result)[:500]}", flush=True)
            
            # 2. Process YouTube transcripts
            youtube_urls = []
            youtube_items = []
            for item in raw_items:
                url = item.get("url", "")
                if "youtube.com" in url or "youtu.be" in url:
                    youtube_urls.append(url)
                    youtube_items.append(item)
            
            transcripts = []
            if youtube_urls:
                print(f"Processing {len(youtube_urls)} YouTube transcripts...", flush=True)
                transcripts = await self._get_videos_transcript_bulk_impl(youtube_urls)
            
            url_to_transcript = dict(zip(youtube_urls, transcripts))

            # 3. Build processed items
            processed = []
            for item in raw_items:
                bid = str(item["bookmark_id"])
                # The MCP server returns bid as keys in the 'results' dict
                article_data = contents_results.get(bid, {})
                content_text = article_data.get("content", "")
                
                p_item = {
                    "title": item.get("title", "Untitled"),
                    "url": item.get("url", ""),
                    "text": content_text,
                    "transcript": url_to_transcript.get(item.get("url", ""), "")
                }
                processed.append(p_item)
            
            return {"processed_items": processed}

        async def generate_summary(state: AgentState) -> Dict[str, Any]:
            """Use the LLM to generate a structured summary digest."""
            processed_items = state.get("processed_items", [])
            if not processed_items:
                return {"structured_digest": {"groups": [{"group_name": "No Content", "summary": "No articles were found for this date.", "items": []}]}}
            
            print("Generating summary with LLM...", flush=True)
            
            # Prepare content data for the prompt
            content_summary = ""
            for i, it in enumerate(processed_items):
                content_summary += f"--- ITEM {i+1} ---\n"
                content_summary += f"TITLE: {it['title']}\n"
                content_summary += f"URL: {it['url']}\n"
                if it['text']:
                    content_summary += f"TEXT: {it['text'][:2000]}...\n" # Truncate to avoid context overflow
                if it['transcript']:
                    content_summary += f"TRANSCRIPT: {it['transcript'][:2000]}...\n"
                content_summary += "\n"

            # Invoke LLM
            prompt = SUMMARIZATION_PROMPT.format_messages(
                target_date=state["target_date"].isoformat(),
                content_data=content_summary
            )
            
            response = await self.llm.ainvoke(prompt)
            
            # Extract JSON from response
            try:
                # Basic JSON extraction - handle possible markdown fences
                content = response.content.strip()
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0].strip()
                
                digest = json.loads(content)
            except Exception as e:
                print(f"Error parsing LLM response as JSON: {e}", flush=True)
                print(f"Raw response: {response.content}", flush=True)
                digest = {"groups": [{"group_name": "Summary Error", "summary": "Could not parse digest JSON.", "items": []}]}
            
            return {
                "structured_digest": digest,
                "messages": [response]
            }

        async def finalize_email(state: AgentState) -> Dict[str, Any]:
            """Format the structured digest into an HTML email."""
            digest = state.get("structured_digest", {})
            target_date = state["target_date"]
            
            subject = f"Daily Digest: {target_date.isoformat()}"
            
            html = f"<h1>Daily Digest for {target_date.isoformat()}</h1>"
            
            for group in digest.get("groups", []):
                html += f"<h2>{group.get('group_name', 'Unnamed Group')}</h2>"
                html += f"<p><em>{group.get('summary', '')}</em></p>"
                html += "<ul>"
                for item in group.get("items", []):
                    html += f"<li><strong><a href='{item.get('url', '#')}'>{item.get('title', 'Untitled')}</a></strong>: {item.get('summary', '')}</li>"
                html += "</ul>"
                html += "<hr/>"
            
            return {
                "email_subject": subject,
                "email_body": html
            }
        
        async def send_email(state: AgentState) -> Dict[str, Any]:
            """Send the email notification."""
            if self.notification_service:
                subject = state["email_subject"]
                body = state["email_body"]
                print(f"Sending email: {subject}", flush=True)
                print(f"Email body: {body}", flush=True)
                await self.notification_service.send_daily_summary(subject, body)
            return {}
        
        # Build the graph
        workflow = StateGraph(AgentState)
        
        workflow.add_node("fetch_bookmarks", fetch_bookmarks)
        workflow.add_node("process_content", fetch_content_and_transcripts)
        workflow.add_node("summarize", generate_summary)
        workflow.add_node("finalize", finalize_email)
        workflow.add_node("send_email", send_email)
        
        workflow.set_entry_point("fetch_bookmarks")
        
        workflow.add_edge("fetch_bookmarks", "process_content")
        workflow.add_edge("process_content", "summarize")
        workflow.add_edge("summarize", "finalize")
        workflow.add_edge("finalize", "send_email")
        workflow.add_edge("send_email", END)
        
        self._graph = workflow.compile(checkpointer=self.checkpointer)
        return self._graph

    @property
    async def graph(self):
        """Get the compiled graph, building it if necessary."""
        if self._graph is None:
            await self.build_graph()
        return self._graph
    
    async def run(self, target_date: date, config: Dict[str, Any] = None):
        """Run the agent for a specific date."""
        print(f"Agent.run called for {target_date}", flush=True)
        graph = await self.graph
        print("Graph retrieved, invoking...", flush=True)
        inputs = {
            "target_date": target_date, 
            "raw_items": [], 
            "processed_items": [], 
            "structured_digest": {}, 
            "email_subject": "", 
            "email_body": ""
        }
        return await graph.ainvoke(inputs, config=config)
