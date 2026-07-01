from typing import Optional
from pydantic import BaseModel, Field
from core.base_plugin import BasePlugin


class ListSessionsRequest(BaseModel):
    agent_id:       Optional[str] = Field(default=None, min_length=1)
    model_provider: Optional[str] = Field(default=None, min_length=1)
    project_id:     Optional[str] = Field(default=None, min_length=1)
    month:          Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")
    model_id:       Optional[str] = Field(default=None, min_length=1)
    from_date:      Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    to_date:        Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    limit:          int           = Field(default=50, ge=1, le=500)
    offset:         int           = Field(default=0, ge=0)


class SessionListItem(BaseModel):
    uuid: str
    project_id: int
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


class ListSessionsData(BaseModel):
    sessions: list[SessionListItem]
    total: int
    limit: int
    offset: int


class ListSessionsResponse(BaseModel):
    success: bool
    data: Optional[ListSessionsData] = None
    error: Optional[str] = None


class ListSessionsPlugin(BasePlugin):

    def __init__(self, http, db, logger):
        self.http = http
        self.db = db
        self.logger = logger

    async def on_boot(self):
        self.http.add_endpoint(
            path="/api/sessions",
            method="GET",
            handler=self.execute,
            tags=["Dashboard"],
            request_model=ListSessionsRequest,
            response_model=ListSessionsResponse,
        )

    async def execute(self, data: dict, context=None):
        try:
            allowed = {"agent_id", "model_provider", "project_id", "month", "model_id", "from_date", "to_date", "limit", "offset"}
            req = ListSessionsRequest(**{k: v for k, v in data.items() if k in allowed})

            rows = await self.db.query(
                """
                SELECT s.uuid, p.id AS project_id, s.project_name, s.agent_id,
                       s.model_id, s.date, s.month, s.user_messages, s.ai_messages,
                       s.input_tokens, s.output_tokens, s.cache_write_tokens, s.cache_read_tokens,
                       s.thoughts_tokens, s.tool_tokens,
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
                LEFT JOIN dashboard_projects p ON p.project_id = s.project_id
                WHERE ($1 IS NULL OR s.agent_id = $1)
                  AND ($2 IS NULL OR m.provider_id = $2)
                  AND ($3 IS NULL OR s.project_id = $3)
                  AND ($4 IS NULL OR s.month = $4)
                  AND ($5 IS NULL OR s.model_id = $5)
                  AND ($6 IS NULL OR SUBSTR(s.date, 1, 10) >= $6)
                  AND ($7 IS NULL OR SUBSTR(s.date, 1, 10) <= $7)
                ORDER BY s.date DESC
                LIMIT $8 OFFSET $9
                """,
                [req.agent_id, req.model_provider, req.project_id, req.month, req.model_id,
                 req.from_date, req.to_date, req.limit, req.offset],
            )

            total_row = await self.db.query_one(
                """
                SELECT COUNT(*) AS total
                FROM dashboard_sessions s
                LEFT JOIN dashboard_models m ON m.id = s.model_id
                WHERE ($1 IS NULL OR s.agent_id = $1)
                  AND ($2 IS NULL OR m.provider_id = $2)
                  AND ($3 IS NULL OR s.project_id = $3)
                  AND ($4 IS NULL OR s.month = $4)
                  AND ($5 IS NULL OR s.model_id = $5)
                  AND ($6 IS NULL OR SUBSTR(s.date, 1, 10) >= $6)
                  AND ($7 IS NULL OR SUBSTR(s.date, 1, 10) <= $7)
                """,
                [req.agent_id, req.model_provider, req.project_id, req.month, req.model_id,
                 req.from_date, req.to_date],
            )

            return {
                "success": True,
                "data": {
                    "sessions": [SessionListItem(**row).model_dump() for row in rows],
                    "total": total_row["total"],
                    "limit": req.limit,
                    "offset": req.offset,
                },
            }
        except Exception as e:
            self.logger.error(f"[ListSessions] Failed to list sessions: {e}")
            return {"success": False, "data": None, "error": "Could not list sessions"}
