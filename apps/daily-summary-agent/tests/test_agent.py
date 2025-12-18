from datetime import date

import pytest

from daily_summary_agent.agent.graph import DailySummaryAgent
from daily_summary_agent.models import ContentItem


# Mock Interface implementations
class MockContentSource:
    async def fetch_content_for_date(self, d):
        return [ContentItem(id="1", title="Test", url="http://test.com", added_at=d, description="desc")]


class MockTranscriptService:
    async def get_transcript(self, url):
        return "Transcribed text"


class MockNotificationService:
    async def send_daily_summary(self, subject, body):
        pass


@pytest.mark.asyncio
async def test_agent_graph_flow(mocker):
    # Mock LLM using RunnableInterface/Lambda
    from langchain_core.messages import AIMessage
    from langchain_core.runnables import RunnableLambda

    async def fake_llm(input):
        content = (
            '{"groups": [{'
            '"group_name": "Test Group", '
            '"summary": "GSum", '
            '"items": [{"id": "1", "title": "Test", "summary": "Sum"}]'
            '}]}'
        )
        return AIMessage(content=content)

    # We need an object that supports pipe (|)
    # RunnableLambda supports it.
    mock_llm = RunnableLambda(fake_llm)

    agent = DailySummaryAgent(
        MockContentSource(),
        MockTranscriptService(),
        MockNotificationService(),
        mock_llm
    )

    # Run graph - Note: compiled graph.ainvoke is needed or invoke if sync wrapper exists,
    # but we are testing the graph execution.
    # LangGraph `invoke` on a compiled graph handles async execution if nodes are async,
    # but usage of `await` suggests `ainvoke`.

    result = await agent.graph.ainvoke({"target_date": date.today()})

    assert "email_body" in result
    assert "Test Group" in result["email_body"]
    assert "content_items" in result
