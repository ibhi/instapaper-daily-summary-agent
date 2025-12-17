"""
Daily Summary Agent using LangGraph ReAct pattern with MCP Tools.

This agent uses MCP tools directly via LLM tool-calling, with the daily_digest
prompt from the MCP server as the system prompt.
"""
import operator
from datetime import date
from typing import Annotated, Any, Dict, List, Optional, Sequence

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_ollama import ChatOllama
from langgraph.graph import END, StateGraph
from langgraph.prebuilt import ToolNode
from typing_extensions import TypedDict

from ..interfaces import NotificationService, TranscriptService


class AgentState(TypedDict):
    """State for the ReAct agent."""
    target_date: date
    messages: Annotated[Sequence[BaseMessage], operator.add]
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
        """Get LangChain-compatible tools from the MCP server."""
        if self._tools is None:
            client = self._get_mcp_client()
            self._tools = await client.get_tools()
        return self._tools

    async def get_daily_digest_prompt(self, target_date: str) -> List[BaseMessage]:
        """Load the daily_digest prompt from the MCP server."""
        client = self._get_mcp_client()
        try:
            messages = await client.get_prompt(
                "instapaper",
                "daily_digest",
                arguments={"target_date": target_date}
            )
            return messages
        except Exception as e:
            print(f"Error loading daily_digest prompt: {e}")
            # Fallback prompt
            return [
                SystemMessage(content=f"""You are a helpful assistant that creates daily reading digests.
                
Create a daily reading digest for articles added to the user's Instapaper on {target_date}.

Use the list_bookmarks tool to fetch articles, filter by date, and create a well-organized summary.
Group articles by topic, provide summaries, and suggest a reading order.""")
            ]

    async def build_graph(self):
        """Build the LangGraph workflow with MCP tools."""
        tools = await self.get_tools()
        
        # Bind tools to the LLM
        llm_with_tools = self.llm.bind_tools(tools)
        
        # Create the tool node
        tool_node = ToolNode(tools)
        
        def should_continue(state: AgentState) -> str:
            """Determine if the agent should continue or finish."""
            messages = state["messages"]
            last_message = messages[-1]
            
            if isinstance(last_message, AIMessage) and last_message.tool_calls:
                return "tools"
            return "finalize"
        
        async def call_model(state: AgentState) -> Dict[str, Any]:
            """Call the LLM with the current messages."""
            messages = state["messages"]
            response = await llm_with_tools.ainvoke(messages)
            return {"messages": [response]}
        
        async def initialize(state: AgentState) -> Dict[str, Any]:
            """Initialize the conversation with the daily_digest prompt."""
            target_date = state["target_date"]
            date_str = target_date.isoformat()
            
            # Load the MCP prompt
            prompt_messages = await self.get_daily_digest_prompt(date_str)
            
            # Add a human message to trigger the agent
            user_message = HumanMessage(
                content=f"Please create a daily digest for {date_str}. Use the available tools to fetch and analyze my Instapaper articles."
            )
            
            return {"messages": list(prompt_messages) + [user_message]}
        
        async def finalize(state: AgentState) -> Dict[str, Any]:
            """Finalize the result and prepare email."""
            messages = state["messages"]
            
            # Get the final AI response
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
            """Send the email notification."""
            if self.notification_service:
                subject = state["email_subject"]
                body = state["email_body"]
                print(f"Sending email: {subject}")
                await self.notification_service.send_daily_summary(subject, body)
            return {}
        
        # Build the graph
        workflow = StateGraph(AgentState)
        
        workflow.add_node("initialize", initialize)
        workflow.add_node("agent", call_model)
        workflow.add_node("tools", tool_node)
        workflow.add_node("finalize", finalize)
        workflow.add_node("send_email", send_email)
        
        workflow.set_entry_point("initialize")
        
        workflow.add_edge("initialize", "agent")
        workflow.add_conditional_edges(
            "agent",
            should_continue,
            {"tools": "tools", "finalize": "finalize"}
        )
        workflow.add_edge("tools", "agent")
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
        graph = await self.build_graph()
        inputs = {"target_date": target_date, "messages": [], "email_subject": "", "email_body": ""}
        return await graph.ainvoke(inputs, config=config)
