from typing import Optional
from pydantic import BaseModel, Field
from core.base_plugin import BasePlugin


class UpdateModelRequest(BaseModel):
    model_id:         str   = Field(min_length=1)
    input_price:      float = Field(ge=0)
    output_price:     float = Field(ge=0)
    cache_write_price: float = Field(ge=0)
    cache_read_price:  float = Field(ge=0)
    thoughts_price:   float = Field(ge=0)
    tool_price:       float = Field(ge=0)


class ModelOut(BaseModel):
    id: str
    provider_id: str
    input_price: float
    output_price: float
    cache_write_price: float
    cache_read_price: float
    thoughts_price: float
    tool_price: float


class UpdateModelResponse(BaseModel):
    success: bool
    data: Optional[ModelOut] = None
    error: Optional[str] = None


class UpdateModelPlugin(BasePlugin):
    def __init__(self, http, db, logger):
        self.http = http
        self.db = db
        self.logger = logger

    async def on_boot(self):
        self.http.add_endpoint(
            "/api/models/{model_id}", "PUT", self.execute,
            tags=["Dashboard"],
            request_model=UpdateModelRequest,
            response_model=UpdateModelResponse,
        )

    async def execute(self, data: dict, context=None):
        try:
            req = UpdateModelRequest(**data)

            updated = await self.db.query_one(
                """
                UPDATE dashboard_models SET
                    input_price       = $2,
                    output_price      = $3,
                    cache_write_price = $4,
                    cache_read_price  = $5,
                    thoughts_price    = $6,
                    tool_price        = $7
                WHERE id = $1
                RETURNING *
                """,
                [req.model_id, req.input_price, req.output_price,
                 req.cache_write_price, req.cache_read_price,
                 req.thoughts_price, req.tool_price],
            )

            if updated is None:
                if context:
                    context.set_status(404)
                return {"success": False, "error": "Model not found"}

            return {"success": True, "data": ModelOut(**updated).model_dump()}

        except Exception as e:
            self.logger.error(f"[UpdateModel] Failed to update model {data.get('model_id')}: {e}")
            return {"success": False, "error": "Failed to update model"}
