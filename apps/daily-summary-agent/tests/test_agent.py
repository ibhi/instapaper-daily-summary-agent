import json
from datetime import date, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from langchain_core.tools import BaseTool

from daily_summary_agent.agent.graph import DailySummaryAgent


# Mock Interface implementations
class MockTranscriptService:
    async def get_transcript(self, url):
        return "Transcribed text"


class MockNotificationService:
    async def send_daily_summary(self, subject, body):
        pass


@pytest.mark.asyncio
async def test_agent_graph_flow(mocker):
    # 1. Mock LLM using Runnable
    async def fake_llm(input):
        content = (
            '{"groups": [{'
            '"group_name": "Test Group", '
            '"summary": "GSum", '
            '"items": [{"title": "Test Article", "url": "http://test.com", "summary": "Sum"}]'
            "}]}"
        )
        return AIMessage(content=content)

    mock_llm = RunnableLambda(fake_llm)

    # 2. Mock MCP Tools
    # Tool 1: list_bookmarks
    mock_list_tool = MagicMock(spec=BaseTool)
    mock_list_tool.name = "list_bookmarks"

    today = date.today()
    ts = datetime.combine(today, datetime.min.time()).timestamp()

    list_result = {
        "bookmarks": [
            {
                "bookmark_id": 123,
                "title": "Test Article",
                "url": "http://test.com",
                "time": ts + 100,  # Within today
            }
        ]
    }
    mock_list_tool.ainvoke = AsyncMock(return_value=[{"text": json.dumps(list_result)}])

    # Tool 2: get_articles_content_bulk
    mock_content_tool = MagicMock(spec=BaseTool)
    mock_content_tool.name = "get_articles_content_bulk"

    content_result = {"results": {"123": {"content": "Test content for article 123"}}}
    mock_content_tool.ainvoke = AsyncMock(return_value=[{"text": json.dumps(content_result)}])

    # 3. Instantiate Agent
    agent = DailySummaryAgent(
        mcp_server_url="http://mock-mcp",
        transcript_service=MockTranscriptService(),
        notification_service=MockNotificationService(),
        llm=mock_llm,
    )

    # Inject mock tools
    agent._tools = [mock_list_tool, mock_content_tool]

    # 4. Run Agent
    result = await agent.run(today)

    # 5. Assertions
    assert "email_body" in result
    assert "Test Group" in result["email_body"]
    assert "Test Article" in result["email_body"]
    assert "processed_items" in result
    assert len(result["processed_items"]) == 1
    assert result["processed_items"][0]["title"] == "Test Article"
