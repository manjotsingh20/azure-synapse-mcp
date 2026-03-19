"""
Basic unit tests for the Azure Synapse MCP server.
Run: pytest tests/ -v
"""

import pytest
from unittest.mock import patch, MagicMock
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


def test_rows_to_dict():
    from server import rows_to_dict

    cursor = MagicMock()
    cursor.description = [("id",), ("name",)]
    cursor.fetchall.return_value = [(1, "Alice"), (2, "Bob")]

    result = rows_to_dict(cursor)
    assert result == [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}]


@pytest.mark.asyncio
async def test_list_tools_count():
    """Ensure we expose the expected number of tools."""
    from server import app
    tools = await app.list_tools()  # type: ignore
    assert len(tools) >= 12, f"Expected ≥12 tools, got {len(tools)}"


@pytest.mark.asyncio
async def test_unknown_tool_returns_error():
    from server import call_tool
    result = await call_tool("nonexistent_tool", {})
    import json
    data = json.loads(result[0].text)
    assert "error" in data
