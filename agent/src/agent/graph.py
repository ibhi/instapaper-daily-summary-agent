"""
Daily Summary Agent using LangGraph ReAct pattern with MCP Tools.

This agent uses MCP tools directly via LLM tool-calling, with the daily_digest
prompt from the MCP server as the system prompt.
"""
from langchain.tools import tool
import asyncio
import operator
from datetime import date
from typing import Annotated, Any, Dict, List, Optional, Sequence

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_ollama import ChatOllama
from langgraph.graph import END, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict

from ..interfaces import NotificationService, TranscriptService
from .prompts import DIGEST_PROMPT

class AgentState(TypedDict):
    """State for the ReAct agent."""
    target_date: date
    messages: Annotated[Sequence[BaseMessage], add_messages]
    email_subject: str
    email_body: str


class DailySummaryAgent:
    """
    A LangGraph ReAct-style agent for generating daily content summaries.
    
    Uses MCP tools directly via LLM tool-calling. The daily_digest prompt
    from the MCP server provides the system context.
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
            import asyncio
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
            
            # Re-ensure get_videos_transcript_bulk is in tools
            found = False
            for t in self._tools:
                if t.name == "get_videos_transcript_bulk":
                    found = True
                    break
            if not found:
                @tool
                async def get_videos_transcript_bulk(urls: List[str]) -> List[str]:
                    """Get transcripts for a list of YouTube video URLs."""
                    return await self._get_videos_transcript_bulk_impl(urls)
                
                self._tools.append(get_videos_transcript_bulk)
                
        return self._tools

    async def _get_videos_transcript_bulk_impl(self, urls: List[str]) -> List[str]:
        if self.transcript_service is None:
            raise ValueError("Transcript service is not initialized")
        tasks = [self.transcript_service.get_transcript(url) for url in urls]
        return await asyncio.gather(*tasks)

    async def get_daily_digest_prompt(self, target_date: str) -> List[BaseMessage]:
        """Load the daily_digest prompt from the prompt template."""
        try:
            messages = DIGEST_PROMPT.format_messages(target_date=target_date)
            return messages
        except Exception as e:
            print(f"Error formatting daily_digest prompt: {e}")
            return [
                SystemMessage(content=f"You are a helpful assistant. Create a daily digest for {target_date}.")
            ]

    async def build_graph(self):
        """Build the LangGraph workflow with MCP tools."""
        tools = await self.get_tools()
        llm_with_tools = self.llm.bind_tools(tools)
        tool_node = ToolNode(tools)
        
        def should_continue(state: AgentState) -> str:
            messages = state["messages"]
            last_message = messages[-1]
            if isinstance(last_message, AIMessage) and last_message.tool_calls:
                return "tools"
            return "finalize"
        
        async def call_model(state: AgentState) -> Dict[str, Any]:
            messages = state["messages"]
            response = await llm_with_tools.ainvoke(messages)
            return {"messages": [response]}
        
        async def initialize(state: AgentState) -> Dict[str, Any]:
            if state.get("messages"):
                return {}
                
            target_date = state["target_date"]
            date_str = target_date.isoformat()
            prompt_messages = await self.get_daily_digest_prompt(date_str)
            
            user_message = HumanMessage(
                content=f"Please create a daily digest for {date_str}. Use the available tools to fetch and analyze my Instapaper articles."
            )
            
            return {"messages": list(prompt_messages) + [user_message]}
        
        async def finalize(state: AgentState) -> Dict[str, Any]:
            messages = state["messages"]
            final_content = ""
            for msg in reversed(messages):
                if isinstance(msg, AIMessage) and msg.content and not msg.tool_calls:
                    final_content = msg.content
                    break
            
            target_date = state["target_date"]
            return {
                "email_subject": f"Daily Digest: {target_date.isoformat()}",
                "email_body": f"<h1>Daily Digest: {target_date}</h1><div>{final_content}</div>"
            }
        
        async def send_email(state: AgentState) -> Dict[str, Any]:
            if self.notification_service:
                subject = state["email_subject"]
                body = state["email_body"]
                await self.notification_service.send_daily_summary(subject, body)
            return {}
        
        workflow = StateGraph(AgentState)
        workflow.add_node("initialize", initialize)
        workflow.add_node("agent", call_model)
        workflow.add_node("tools", tool_node)
        workflow.add_node("finalize", finalize)
        workflow.add_node("send_email", send_email)
        
        workflow.set_entry_point("initialize")
        workflow.add_edge("initialize", "agent")
        workflow.add_conditional_edges("agent", should_continue, {"tools": "tools", "finalize": "finalize"})
        workflow.add_edge("tools", "agent")
        workflow.add_edge("finalize", "send_email")
        workflow.add_edge("send_email", END)
        
        self._graph = workflow.compile(checkpointer=self.checkpointer)
        return self._graph

    @property
    async def graph(self):
        if self._graph is None:
            await self.build_graph()
        return self._graph
    
    async def run(self, target_date: date, config: Dict[str, Any] = None):
        graph = await self.graph
        inputs = {"target_date": target_date, "messages": [], "email_subject": "", "email_body": ""}
        return await graph.ainvoke(inputs, config=config)
