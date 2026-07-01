from typing import Optional
from pydantic import BaseModel, Field
from core.base_plugin import BasePlugin


class GetProjectRequest(BaseModel):
    id:         int            = Field(ge=1)
    month:      Optional[str]  = Field(default=None, pattern=r"^\d{4}-\d{2}$")
    from_date:  Optional[str]  = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    to_date:    Optional[str]  = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    limit:      int            = Field(default=50, ge=1, le=500)
    offset:     int            = Field(default=0, ge=0)


class SessionOut(BaseModel):
    uuid: str
    date: str
    month: str
    model_id: str
    user_messages: int
    ai_messages: int
    input_tokens: int
    output_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int
    thoughts_tokens: int
    tool_tokens: int
    total_cost: float


class ModelStats(BaseModel):
    model_id: str
    agent_id: str
    sessions: int
    messages: int
    input_tokens: int
    output_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int
    thoughts_tokens: int
    tool_tokens: int
    total_cost: float


class ProjectDetail(BaseModel):
    id: str
    name: str
    agent_id: str
    session_count: int
    total_cost: float
    last_active: Optional[str]
    input_tokens: int
    output_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int
    thoughts_tokens: int
    tool_tokens: int
    by_model: list[ModelStats]
    sessions: list[SessionOut]
    sessions_total: int
    sessions_limit: int
    sessions_offset: int
    available_months: list[str]


class GetProjectResponse(BaseModel):
    success: bool
    data: Optional[ProjectDetail] = None
    error: Optional[str] = None


_COST_EXPR = """
    (s.input_tokens       / 1000000.0) * m.input_price      +
    (s.output_tokens      / 1000000.0) * m.output_price      +
    (s.cache_write_tokens / 1000000.0) * m.cache_write_price +
    (s.cache_read_tokens  / 1000000.0) * m.cache_read_price  +
    (s.thoughts_tokens    / 1000000.0) * m.thoughts_price    +
    (s.tool_tokens        / 1000000.0) * m.tool_price
"""

_DATE_FILTER = "AND ($3 IS NULL OR SUBSTR(s.date, 1, 10) >= $3) AND ($4 IS NULL OR SUBSTR(s.date, 1, 10) <= $4)"


class GetProjectPlugin(BasePlugin):
    def __init__(self, http, db, logger):
        self.http = http
        self.db = db
        self.logger = logger

    async def on_boot(self):
        self.http.add_endpoint(
            "/api/projects/detail", "GET", self.execute,
            tags=["Dashboard"],
            request_model=GetProjectRequest,
            response_model=GetProjectResponse,
        )

    async def execute(self, data: dict, context=None):
        try:
            req = GetProjectRequest(**data)

            header = await self.db.query_one(
                f"""
                SELECT
                    p.id                                   AS id,
                    MIN(s.project_name)                    AS name,
                    CASE WHEN COUNT(DISTINCT s.agent_id) > 1 THEN 'multiple' ELSE MIN(s.agent_id) END AS agent_id,
                    COUNT(*)                               AS session_count,
                    COALESCE(SUM({_COST_EXPR}), 0)         AS total_cost,
                    MAX(s.date)                            AS last_active,
                    COALESCE(SUM(s.input_tokens), 0)       AS input_tokens,
                    COALESCE(SUM(s.output_tokens), 0)      AS output_tokens,
                    COALESCE(SUM(s.cache_write_tokens), 0) AS cache_write_tokens,
                    COALESCE(SUM(s.cache_read_tokens), 0)  AS cache_read_tokens,
                    COALESCE(SUM(s.thoughts_tokens), 0)    AS thoughts_tokens,
                    COALESCE(SUM(s.tool_tokens), 0)        AS tool_tokens
                FROM dashboard_projects p
                JOIN dashboard_sessions s ON s.project_id = p.project_id
                LEFT JOIN dashboard_models m ON m.id = s.model_id
                WHERE p.id = $1
                GROUP BY p.id
                """,
                [req.id],
            )

            if header is None:
                if context:
                    context.set_status(404)
                return {"success": False, "error": "Project not found"}

            project_id = await self.db.query_one(
                "SELECT project_id FROM dashboard_projects WHERE id = $1", [req.id]
            )
            pid = project_id["project_id"]

            sessions = await self.db.query(
                f"""
                SELECT s.uuid, s.date, s.month, s.model_id, s.user_messages, s.ai_messages,
                       s.input_tokens, s.output_tokens, s.cache_write_tokens, s.cache_read_tokens,
                       s.thoughts_tokens, s.tool_tokens,
                       COALESCE({_COST_EXPR}, 0) AS total_cost
                FROM dashboard_sessions s
                LEFT JOIN dashboard_models m ON m.id = s.model_id
                WHERE s.project_id = $1
                  AND ($2 IS NULL OR s.month = $2)
                  {_DATE_FILTER}
                ORDER BY s.date DESC
                LIMIT $5 OFFSET $6
                """,
                [pid, req.month, req.from_date, req.to_date, req.limit, req.offset],
            )

            sessions_total = await self.db.query_one(
                f"""
                SELECT COUNT(*) AS total
                FROM dashboard_sessions s
                WHERE s.project_id = $1
                  AND ($2 IS NULL OR s.month = $2)
                  {_DATE_FILTER}
                """,
                [pid, req.month, req.from_date, req.to_date],
            )

            by_model = await self.db.query(
                f"""
                SELECT
                    s.model_id,
                    s.agent_id,
                    COUNT(*)                               AS sessions,
                    SUM(s.user_messages + s.ai_messages)   AS messages,
                    COALESCE(SUM(s.input_tokens), 0)       AS input_tokens,
                    COALESCE(SUM(s.output_tokens), 0)      AS output_tokens,
                    COALESCE(SUM(s.cache_write_tokens), 0) AS cache_write_tokens,
                    COALESCE(SUM(s.cache_read_tokens), 0)  AS cache_read_tokens,
                    COALESCE(SUM(s.thoughts_tokens), 0)    AS thoughts_tokens,
                    COALESCE(SUM(s.tool_tokens), 0)        AS tool_tokens,
                    COALESCE(SUM({_COST_EXPR}), 0)         AS total_cost
                FROM dashboard_sessions s
                LEFT JOIN dashboard_models m ON m.id = s.model_id
                WHERE s.project_id = $1
                  AND ($2 IS NULL OR s.month = $2)
                  {_DATE_FILTER}
                GROUP BY s.model_id, s.agent_id
                ORDER BY total_cost DESC
                """,
                [pid, req.month, req.from_date, req.to_date],
            )

            months = await self.db.query(
                "SELECT DISTINCT month FROM dashboard_sessions WHERE project_id = $1 ORDER BY month DESC",
                [pid],
            )

            project_dict = dict(header)
            if req.month is not None or req.from_date is not None or req.to_date is not None:
                project_dict["total_cost"] = sum(s["total_cost"] for s in sessions)
                project_dict["session_count"] = sessions_total["total"]

            return {
                "success": True,
                "data": {
                    **project_dict,
                    "by_model": [ModelStats(**row).model_dump() for row in by_model],
                    "sessions": [SessionOut(**s).model_dump() for s in sessions],
                    "sessions_total": sessions_total["total"],
                    "sessions_limit": req.limit,
                    "sessions_offset": req.offset,
                    "available_months": [r["month"] for r in months],
                },
            }

        except Exception as e:
            self.logger.error(f"[GetProject] Failed to get project {data.get('id')}: {e}")
            return {"success": False, "error": "Failed to retrieve project"}
