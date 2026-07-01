from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field
from core.base_plugin import BasePlugin


class GetSummaryRequest(BaseModel):
    month:     Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")
    from_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    to_date:   Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class TokenCounts(BaseModel):
    input: int
    output: int
    cache_write: int
    cache_read: int
    thoughts: int
    tool: int


class TotalSummary(BaseModel):
    projects: int
    sessions: int
    cost: float
    tokens: TokenCounts


class AgentSummary(BaseModel):
    projects: int
    sessions: int
    cost: float
    tokens: TokenCounts


class TopProject(BaseModel):
    id: int
    name: str
    agent_id: str
    cost: float


class SummaryData(BaseModel):
    total: TotalSummary
    by_agent: dict[str, AgentSummary]
    top_projects: list[TopProject]
    available_months: list[str]
    generated_at: str


class GetSummaryResponse(BaseModel):
    success: bool
    data: Optional[SummaryData] = None
    error: Optional[str] = None


_COST_EXPR = """
    (s.input_tokens       / 1000000.0) * m.input_price      +
    (s.output_tokens      / 1000000.0) * m.output_price      +
    (s.cache_write_tokens / 1000000.0) * m.cache_write_price +
    (s.cache_read_tokens  / 1000000.0) * m.cache_read_price  +
    (s.thoughts_tokens    / 1000000.0) * m.thoughts_price    +
    (s.tool_tokens        / 1000000.0) * m.tool_price
"""

_DATE_FILTER = """
    AND ($1 IS NULL OR s.month = $1)
    AND ($2 IS NULL OR SUBSTR(s.date, 1, 10) >= $2)
    AND ($3 IS NULL OR SUBSTR(s.date, 1, 10) <= $3)
"""


class GetSummaryPlugin(BasePlugin):
    def __init__(self, http, db, logger):
        self.http = http
        self.db = db
        self.logger = logger

    async def on_boot(self):
        self.http.add_endpoint(
            "/api/summary", "GET", self.execute,
            tags=["Dashboard"],
            request_model=GetSummaryRequest,
            response_model=GetSummaryResponse,
        )

    async def execute(self, data: dict, context=None):
        try:
            req = GetSummaryRequest(**data)
            params = [req.month, req.from_date, req.to_date]

            global_row = await self.db.query_one(
                f"""
                SELECT
                    COUNT(DISTINCT s.project_id)           AS projects,
                    COUNT(*)                               AS sessions,
                    COALESCE(SUM({_COST_EXPR}), 0)         AS cost,
                    COALESCE(SUM(s.input_tokens), 0)       AS input_tokens,
                    COALESCE(SUM(s.output_tokens), 0)      AS output_tokens,
                    COALESCE(SUM(s.cache_write_tokens), 0) AS cache_write_tokens,
                    COALESCE(SUM(s.cache_read_tokens), 0)  AS cache_read_tokens,
                    COALESCE(SUM(s.thoughts_tokens), 0)    AS thoughts_tokens,
                    COALESCE(SUM(s.tool_tokens), 0)        AS tool_tokens
                FROM dashboard_sessions s
                LEFT JOIN dashboard_models m ON m.id = s.model_id
                WHERE 1=1 {_DATE_FILTER}
                """,
                params,
            )

            agent_rows = await self.db.query(
                f"""
                SELECT
                    s.agent_id,
                    COUNT(DISTINCT s.project_id)           AS projects,
                    COUNT(*)                               AS sessions,
                    COALESCE(SUM({_COST_EXPR}), 0)         AS cost,
                    COALESCE(SUM(s.input_tokens), 0)       AS input_tokens,
                    COALESCE(SUM(s.output_tokens), 0)      AS output_tokens,
                    COALESCE(SUM(s.cache_write_tokens), 0) AS cache_write_tokens,
                    COALESCE(SUM(s.cache_read_tokens), 0)  AS cache_read_tokens,
                    COALESCE(SUM(s.thoughts_tokens), 0)    AS thoughts_tokens,
                    COALESCE(SUM(s.tool_tokens), 0)        AS tool_tokens
                FROM dashboard_sessions s
                LEFT JOIN dashboard_models m ON m.id = s.model_id
                WHERE 1=1 {_DATE_FILTER}
                GROUP BY s.agent_id
                """,
                params,
            )

            top_rows = await self.db.query(
                f"""
                SELECT
                    p.id                           AS id,
                    MIN(s.project_name)            AS name,
                    CASE WHEN COUNT(DISTINCT s.agent_id) > 1 THEN 'multiple' ELSE MIN(s.agent_id) END AS agent_id,
                    COALESCE(SUM({_COST_EXPR}), 0) AS cost
                FROM dashboard_projects p
                JOIN dashboard_sessions s ON s.project_id = p.project_id
                LEFT JOIN dashboard_models m ON m.id = s.model_id
                WHERE 1=1 {_DATE_FILTER}
                GROUP BY p.id
                ORDER BY cost DESC
                LIMIT 5
                """,
                params,
            )

            month_rows = await self.db.query(
                "SELECT DISTINCT month FROM dashboard_sessions ORDER BY month DESC", [],
            )

            g = global_row or {}
            return {
                "success": True,
                "data": {
                    "total": {
                        "projects": g.get("projects", 0),
                        "sessions": g.get("sessions", 0),
                        "cost": g.get("cost", 0),
                        "tokens": {
                            "input": g.get("input_tokens", 0),
                            "output": g.get("output_tokens", 0),
                            "cache_write": g.get("cache_write_tokens", 0),
                            "cache_read": g.get("cache_read_tokens", 0),
                            "thoughts": g.get("thoughts_tokens", 0),
                            "tool": g.get("tool_tokens", 0),
                        },
                    },
                    "by_agent": {
                        row["agent_id"]: {
                            "projects": row["projects"],
                            "sessions": row["sessions"],
                            "cost": row["cost"],
                            "tokens": {
                                "input": row["input_tokens"],
                                "output": row["output_tokens"],
                                "cache_write": row["cache_write_tokens"],
                                "cache_read": row["cache_read_tokens"],
                                "thoughts": row["thoughts_tokens"],
                                "tool": row["tool_tokens"],
                            },
                        }
                        for row in agent_rows
                    },
                    "top_projects": [
                        {"id": r["id"], "name": r["name"], "agent_id": r["agent_id"], "cost": r["cost"]}
                        for r in top_rows
                    ],
                    "available_months": [r["month"] for r in month_rows],
                    "generated_at": datetime.utcnow().isoformat(),
                },
            }

        except Exception as e:
            self.logger.error(f"[GetSummary] Failed to get summary: {e}")
            return {"success": False, "error": "Failed to retrieve summary"}
