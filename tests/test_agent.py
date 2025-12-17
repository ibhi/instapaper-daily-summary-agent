import pytest
from unittest.mock import MagicMock
from src.agent.graph import DailySummaryAgent
from src.models import ContentItem
from src.agent.state import AgentState
from datetime import date

# Mock Interface implementations
class MockContentSource:
    def fetch_content_for_date(self, d):
        return [ContentItem(
            id="1", title="Test", url="http://test.com", added_at=d, description="desc"
        )]

class MockTranscriptService:
    def get_transcript(self, url):
        return "Transcribed text"

class MockNotificationService:
    def send_daily_summary(self, subject, body):
        pass

def test_agent_graph_flow(mocker):
    # Mock LLM using RunnableInterface/Lambda
    from langchain_core.messages import AIMessage
    from langchain_core.runnables import RunnableLambda

    def fake_llm(input):
        return AIMessage(content='{"groups": [{"group_name": "Test Group", "summary": "GSum", "items": [{"id": "1", "title": "Test", "summary": "Sum"}]}]}')
    
    # We need an object that supports pipe (|)
    # RunnableLambda supports it.
    mock_llm = RunnableLambda(fake_llm)
    
    agent = DailySummaryAgent(
        MockContentSource(),
        MockTranscriptService(),
        MockNotificationService(),
        mock_llm
    )
    
    # Run graph
    result = agent.graph.invoke({"target_date": date.today()})
    
    assert "email_body" in result
    assert "Test Group" in result["email_body"]
    assert "content_items" in result
