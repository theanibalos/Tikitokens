from typing import Optional
from pydantic import BaseModel, Field
from core.base_plugin import BasePlugin


class ListProjectsRequest(BaseModel):
    agent_id:  Optional[str] = Field(default=None, min_length=1)
    month:     Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")
    from_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    to_date:   Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    sort_by:   Optional[str] = Field(default="cost", pattern="^(cost|messages|tokens|output_tokens|sessions|last_active)$")
    limit:     int           = Field(default=50, ge=1, le=500)
    offset:    int           = Field(default=0, ge=0)


class ProjectOut(BaseModel):
    id: int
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


class ListProjectsData(BaseModel):
    projects: list[ProjectOut]
    total: int
    limit: int
    offset: int


class ListProjectsResponse(BaseModel):
    success: bool
    data: Optional[ListProjectsData] = None
    error: Optional[str] = None


class ListProjectsPlugin(BasePlugin):
    def __init__(self, http, db, logger):
        self.http = http
        self.db = db
        self.logger = logger

    async def on_boot(self):
        self.http.add_endpoint(
            "/api/projects", "GET", self.execute,
            tags=["Dashboard"],
            request_model=ListProjectsRequest,
            response_model=ListProjectsResponse,
        )

    _ORDER = {
        "cost":        "total_cost DESC",
        "messages":    "(SUM(s.user_messages) + SUM(s.ai_messages)) DESC",
        "tokens":        "COALESCE(SUM(s.input_tokens),0) DESC",
        "output_tokens": "COALESCE(SUM(s.output_tokens),0) DESC",
        "sessions":      "session_count DESC",
        "last_active": "last_active DESC",
    }

    async def execute(self, data: dict, context=None):
        try:
            allowed = {"agent_id", "month", "from_date", "to_date", "sort_by", "limit", "offset"}
            req = ListProjectsRequest(**{k: v for k, v in data.items() if k in allowed})
            order = self._ORDER.get(req.sort_by or "cost", "total_cost DESC")

            rows = await self.db.query(
                f"""
                SELECT
                    p.id                                   AS id,
                    MIN(s.project_name)                    AS name,
                    CASE WHEN COUNT(DISTINCT s.agent_id) > 1 THEN 'multiple' ELSE MIN(s.agent_id) END AS agent_id,
                    COUNT(*)                               AS session_count,
                    COALESCE(SUM(
                        (s.input_tokens       / 1000000.0) * m.input_price      +
                        (s.output_tokens      / 1000000.0) * m.output_price      +
                        (s.cache_write_tokens / 1000000.0) * m.cache_write_price +
                        (s.cache_read_tokens  / 1000000.0) * m.cache_read_price  +
                        (s.thoughts_tokens    / 1000000.0) * m.thoughts_price    +
                        (s.tool_tokens        / 1000000.0) * m.tool_price
                    ), 0)                                  AS total_cost,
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
                WHERE ($1 IS NULL OR s.agent_id = $1)
                  AND ($2 IS NULL OR s.month = $2)
                  AND ($3 IS NULL OR SUBSTR(s.date, 1, 10) >= $3)
                  AND ($4 IS NULL OR SUBSTR(s.date, 1, 10) <= $4)
                GROUP BY p.id
                ORDER BY {order}
                LIMIT $5 OFFSET $6
                """,
                [req.agent_id, req.month, req.from_date, req.to_date, req.limit, req.offset],
            )

            total_row = await self.db.query_one(
                """
                SELECT COUNT(DISTINCT s.project_id) AS total
                FROM dashboard_sessions s
                WHERE ($1 IS NULL OR s.agent_id = $1)
                  AND ($2 IS NULL OR s.month = $2)
                  AND ($3 IS NULL OR SUBSTR(s.date, 1, 10) >= $3)
                  AND ($4 IS NULL OR SUBSTR(s.date, 1, 10) <= $4)
                """,
                [req.agent_id, req.month, req.from_date, req.to_date],
            )

            return {
                "success": True,
                "data": {
                    "projects": [ProjectOut(**row).model_dump() for row in rows],
                    "total": total_row["total"],
                    "limit": req.limit,
                    "offset": req.offset,
                },
            }

        except Exception as e:
            self.logger.error(f"[ListProjects] Failed to list projects: {e}")
            return {"success": False, "error": "Failed to retrieve projects"}
