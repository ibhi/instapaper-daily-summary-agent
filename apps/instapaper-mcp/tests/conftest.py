import pytest
from unittest.mock import AsyncMock, patch

@pytest.fixture
def mock_client():
    with patch("instapaper_mcp.tools.instapaper") as mock:
        yield mock

@pytest.fixture
def mock_instapaper_client():
    with patch("instapaper_mcp.client.instapaper_client") as mock:
        yield mock
