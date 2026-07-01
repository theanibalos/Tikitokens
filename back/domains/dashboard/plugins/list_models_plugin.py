from typing import Optional
from pydantic import BaseModel, Field
from core.base_plugin import BasePlugin


class ListModelsRequest(BaseModel):
    provider_id: Optional[str] = Field(default=None, pattern="^(claude|gemini)$")
    month:       Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")
    from_date:   Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    to_date:     Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class ModelOut(BaseModel):
    id: str
    provider_id: str
    input_price: float
    output_price: float
    cache_write_price: float
    cache_read_price: float
    thoughts_price: float
    tool_price: float
    session_count: int
    project_count: int
    total_cost: float
    input_tokens: int
    output_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int
    thoughts_tokens: int
    tool_tokens: int


class ListModelsData(BaseModel):
    models: list[ModelOut]


class ListModelsResponse(BaseModel):
    success: bool
    data: Optional[ListModelsData] = None
    error: Optional[str] = None


class ListModelsPlugin(BasePlugin):
    def __init__(self, http, db, logger):
        self.http = http
        self.db = db
        self.logger = logger

    async def on_boot(self):
        self.http.add_endpoint(
            "/api/models", "GET", self.execute,
            tags=["Dashboard"],
            request_model=ListModelsRequest,
            response_model=ListModelsResponse,
        )

    async def execute(self, data: dict, context=None):
        try:
            req = ListModelsRequest(**{k: v for k, v in data.items() if k in {"provider_id", "month", "from_date", "to_date"}})

            rows = await self.db.query(
                """
                SELECT
                    m.id, m.provider_id,
                    m.input_price, m.output_price, m.cache_write_price,
                    m.cache_read_price, m.thoughts_price, m.tool_price,
                    COUNT(s.id)                            AS session_count,
                    COUNT(DISTINCT s.project_id)           AS project_count,
                    COALESCE(SUM(
                        (s.input_tokens       / 1000000.0) * m.input_price      +
                        (s.output_tokens      / 1000000.0) * m.output_price      +
                        (s.cache_write_tokens / 1000000.0) * m.cache_write_price +
                        (s.cache_read_tokens  / 1000000.0) * m.cache_read_price  +
                        (s.thoughts_tokens    / 1000000.0) * m.thoughts_price    +
                        (s.tool_tokens        / 1000000.0) * m.tool_price
                    ), 0)                                  AS total_cost,
                    COALESCE(SUM(s.input_tokens), 0)       AS input_tokens,
                    COALESCE(SUM(s.output_tokens), 0)      AS output_tokens,
                    COALESCE(SUM(s.cache_write_tokens), 0) AS cache_write_tokens,
                    COALESCE(SUM(s.cache_read_tokens), 0)  AS cache_read_tokens,
                    COALESCE(SUM(s.thoughts_tokens), 0)    AS thoughts_tokens,
                    COALESCE(SUM(s.tool_tokens), 0)        AS tool_tokens
                FROM dashboard_models m
                LEFT JOIN dashboard_sessions s
                       ON s.model_id = m.id
                      AND ($2 IS NULL OR s.month = $2)
                      AND ($3 IS NULL OR SUBSTR(s.date, 1, 10) >= $3)
                      AND ($4 IS NULL OR SUBSTR(s.date, 1, 10) <= $4)
                WHERE ($1 IS NULL OR m.provider_id = $1)
                GROUP BY m.id
                ORDER BY total_cost DESC
                """,
                [req.provider_id, req.month, req.from_date, req.to_date],
            )

            return {"success": True, "data": {"models": [ModelOut(**row).model_dump() for row in rows]}}

        except Exception as e:
            self.logger.error(f"[ListModels] Failed to list models: {e}")
            return {"success": False, "error": "Failed to retrieve models"}
