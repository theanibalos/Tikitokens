"""
DashboardSession — Mirror of the `dashboard_sessions` table.

Token columns unused by a provider are stored as 0:
  Claude  → thoughts_tokens = 0, tool_tokens = 0, cache_write holds cache_creation
  Gemini  → cache_write_tokens = 0, cache_read holds cached tokens
"""

from pydantic import BaseModel


class DashboardSession(BaseModel):
    id: int
    uuid: str
    project_id: str
    project_name: str
    agent_id: str
    model_id: str
    date: str
    month: str
    user_messages: int
    ai_messages: int
    input_tokens: int
    output_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int
    thoughts_tokens: int
    tool_tokens: int
    total_cost: float
    parsed_at: str
