import pytest
from instapaper_mcp.prompts import weekly_reading_digest, research_synthesis

def test_weekly_reading_digest_prompt():
    result = weekly_reading_digest()
    assert "weekly reading digest" in result.lower()

def test_research_synthesis_prompt():
    result = research_synthesis(topic="AI")
    assert '"AI"' in result
    assert "synthesis" in result.lower()
