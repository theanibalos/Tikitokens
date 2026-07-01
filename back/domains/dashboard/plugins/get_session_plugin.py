from typing import Optional
from pydantic import BaseModel, Field
from core.base_plugin import BasePlugin


class GetSessionRequest(BaseModel):
    uuid: str = Field(min_length=1)


class SessionDetail(BaseModel):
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


class GetSessionResponse(BaseModel):
    success: bool
    data: Optional[SessionDetail] = None
    error: Optional[str] = None


class GetSessionPlugin(BasePlugin):

    def __init__(self, http, db, logger):
        self.http = http
        self.db = db
        self.logger = logger

    async def on_boot(self):
        self.http.add_endpoint(
            path="/api/sessions/{uuid}",
            method="GET",
            handler=self.execute,
            tags=["Dashboard"],
            response_model=GetSessionResponse,
        )

    async def execute(self, data: dict, context=None):
        try:
            req = GetSessionRequest(uuid=data.get("uuid", ""))

            row = await self.db.query_one(
                """
                SELECT s.uuid, s.project_id, s.project_name, s.agent_id, s.model_id,
                       s.date, s.month, s.user_messages, s.ai_messages,
                       s.input_tokens, s.output_tokens, s.cache_write_tokens, s.cache_read_tokens,
                       s.thoughts_tokens, s.tool_tokens, s.parsed_at,
                       COALESCE(
                           (s.input_tokens       / 1000000.0) * m.input_price      +
                           (s.output_tokens      / 1000000.0) * m.output_price      +
                           (s.cache_write_tokens / 1000000.0) * m.cache_write_price +
                           (s.cache_read_tokens  / 1000000.0) * m.cache_read_price  +
                           (s.thoughts_tokens    / 1000000.0) * m.thoughts_price    +
                           (s.tool_tokens        / 1000000.0) * m.tool_price
                       , 0) AS total_cost
                FROM dashboard_sessions s
                LEFT JOIN dashboard_models m ON m.id = s.model_id
                WHERE s.uuid = $1
                """,
                [req.uuid],
            )

            if not row:
                if context:
                    context.set_status(404)
                return {"success": False, "error": "Session not found"}

            return {"success": True, "data": SessionDetail(**row).model_dump()}
        except Exception as e:
            self.logger.error(f"[GetSession] Failed to fetch session {data.get('uuid')}: {e}")
            return {"success": False, "data": None, "error": "Could not fetch session"}
