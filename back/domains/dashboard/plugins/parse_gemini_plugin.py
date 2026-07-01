import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from pydantic import BaseModel
from core.base_plugin import BasePlugin

_AGENT_ID = "gemini-cli"
_MODEL_PROVIDER = "gemini"
_PROVIDER_BASE_DIR = "~/.gemini/tmp"
_HISTORY_BASE_DIR = "~/.gemini/history"
_FALLBACK_MODEL = "gemini-3-flash-preview"


class ParseGeminiRequest(BaseModel):
    pass


class ParseGeminiResponse(BaseModel):
    success: bool
    data: Optional[dict] = None
    error: Optional[str] = None


class ParseGeminiPlugin(BasePlugin):

    def __init__(self, http, db, event_bus, logger, config, scheduler):
        self.http = http
        self.db = db
        self.bus = event_bus
        self.logger = logger
        self.config = config
        self.scheduler = scheduler

    async def on_boot(self):
        self.http.add_endpoint(
            "/api/parse/gemini", "POST", self.execute,
            tags=["Dashboard"],
            request_model=ParseGeminiRequest,
            response_model=ParseGeminiResponse,
        )
        await self.bus.subscribe("dashboard.file_changed", self._on_file_changed)
        self.scheduler.add_one_shot(
            datetime.now(timezone.utc),
            self._full_parse,
            job_id="parse_gemini_initial",
        )

    async def _on_file_changed(self, event):
        if event.payload.get("agent_id") != _AGENT_ID:
            return
        project_id = event.payload.get("project_id", "")
        if not project_id:
            return
        base_dir = Path(self.config.get("GEMINI_CHATS_DIR", _PROVIDER_BASE_DIR)).expanduser()
        project_dir = base_dir / project_id
        if project_dir.exists():
            prices_cache = await self._load_prices()
            await self._parse_project_dir(project_dir, prices_cache)

    async def execute(self, data: dict, context=None):
        try:
            stats = await self._full_parse()
            return {"success": True, "data": stats}
        except Exception as e:
            self.logger.error(f"[ParseGemini] Error in execute: {e}")
            return {"success": False, "error": "Parse failed", "data": None}

    async def _load_prices(self) -> dict:
        rows = await self.db.query(
            "SELECT id, input_price, output_price, cache_read_price, thoughts_price, tool_price "
            "FROM dashboard_models WHERE provider_id = $1",
            [_MODEL_PROVIDER],
        )
        return {row["id"]: row for row in rows}

    async def _full_parse(self) -> dict:
        base_dir = Path(self.config.get("GEMINI_CHATS_DIR", _PROVIDER_BASE_DIR)).expanduser()

        if not base_dir.exists():
            self.logger.warning(f"[ParseGemini] Directory not found: {base_dir}")
            return {"sessions_upserted": 0, "projects": 0, "duration_ms": 0.0}

        t0 = time.monotonic()
        prices_cache = await self._load_prices()
        sessions_upserted = 0
        projects = 0

        for entry in base_dir.iterdir():
            if entry.is_dir():
                count = await self._parse_project_dir(entry, prices_cache)
                sessions_upserted += count
                projects += 1

        duration_ms = (time.monotonic() - t0) * 1000
        self.logger.info(f"[ParseGemini] Parsed {projects} projects, {sessions_upserted} sessions in {duration_ms:.1f}ms")
        return {"sessions_upserted": sessions_upserted, "projects": projects, "duration_ms": round(duration_ms, 2)}

    async def _resolve_prices(self, model_id: str, prices_cache: dict) -> dict:
        if model_id in prices_cache:
            return prices_cache[model_id]
        fallback = prices_cache.get(_FALLBACK_MODEL) or next(iter(prices_cache.values()), None)
        if fallback is None:
            return {"input_price": 0, "output_price": 0, "cache_read_price": 0, "thoughts_price": 0, "tool_price": 0}
        await self.db.execute(
            """
            INSERT INTO dashboard_models (id, provider_id, input_price, output_price,
                cache_write_price, cache_read_price, thoughts_price, tool_price)
            VALUES ($1, $2, $3, $4, 0, $5, $6, $7)
            ON CONFLICT(id) DO NOTHING
            """,
            [model_id, _MODEL_PROVIDER,
             fallback["input_price"], fallback["output_price"],
             fallback["cache_read_price"], fallback["thoughts_price"], fallback["tool_price"]],
        )
        self.logger.warning(f"[ParseGemini] Unknown model '{model_id}' — inserted with fallback prices")
        prices_cache[model_id] = fallback
        return fallback

    async def _parse_project_dir(self, project_dir: Path, prices_cache: dict) -> int:
        project_id = project_dir.name
        project_name = project_dir.name

        project_root_file = Path(_HISTORY_BASE_DIR).expanduser() / project_dir.name / ".project_root"
        if project_root_file.exists():
            try:
                root = project_root_file.read_text().strip()
                if root:
                    # Use the real filesystem path as canonical project_id so that
                    # the same directory is the same project across all agents.
                    project_id = root
                    parts = root.strip("/").split("/")
                    project_name = "/".join(parts[-2:]) if len(parts) >= 2 else parts[-1]
            except Exception as e:
                self.logger.warning(f"[ParseGemini] Could not read .project_root for {project_dir.name}: {e}")

        chats_subdir = project_dir / "chats"
        jsonl_files = list(chats_subdir.glob("*.jsonl")) if chats_subdir.exists() else list(project_dir.glob("*.jsonl"))

        sessions_upserted = 0

        for jsonl_file in jsonl_files:
            uuid = jsonl_file.stem

            input_tokens = 0
            output_tokens = 0
            cache_read_tokens = 0
            thoughts_tokens = 0
            tool_tokens = 0
            user_messages = 0
            ai_messages = 0
            model = _FALLBACK_MODEL
            timestamp = ""

            try:
                lines = jsonl_file.read_text(encoding="utf-8").splitlines()
            except Exception as e:
                self.logger.warning(f"[ParseGemini] Could not read {jsonl_file}: {e}")
                continue

            for raw_line in lines:
                raw_line = raw_line.strip()
                if not raw_line:
                    continue
                try:
                    line = json.loads(raw_line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(line, dict):
                    continue

                line_type = line.get("type", "")
                if line_type == "user":
                    content = line.get("content") or []
                    # Tool results also have type "user"; only count real user text
                    if any(isinstance(c, dict) and c.get("text") for c in content):
                        user_messages += 1
                elif line_type == "gemini":
                    tok = line.get("tokens")
                    if tok:
                        # Only entries with tokens represent a billed AI turn;
                        # tool-call entries reuse the same turn without new tokens.
                        ai_messages += 1
                        raw_input = tok.get("input", 0)
                        cached = tok.get("cached", 0)
                        input_tokens += raw_input - cached
                        output_tokens += tok.get("output", 0)
                        cache_read_tokens += cached
                        thoughts_tokens += tok.get("thoughts", 0)
                        tool_tokens += tok.get("tool", 0)
                    detected_model = line.get("model", "")
                    if detected_model:
                        model = detected_model
                    detected_ts = line.get("timestamp", "")
                    if detected_ts:
                        timestamp = detected_ts

            await self._resolve_prices(model, prices_cache)

            try:
                dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00")) if timestamp else datetime.now(timezone.utc)
                date_str = dt.strftime("%Y-%m-%d %H:%M")
                month_str = dt.strftime("%Y-%m")
            except Exception:
                now = datetime.now(timezone.utc)
                date_str = now.strftime("%Y-%m-%d %H:%M")
                month_str = now.strftime("%Y-%m")

            if ai_messages == 0 and user_messages == 0:
                continue

            parsed_at = datetime.now(timezone.utc).isoformat()

            await self.db.execute(
                """
                INSERT INTO dashboard_projects (project_id, project_name)
                VALUES ($1, $2)
                ON CONFLICT(project_id) DO UPDATE SET project_name = excluded.project_name
                """,
                [project_id, project_name],
            )

            await self.db.execute(
                """
                INSERT INTO dashboard_sessions (
                    uuid, project_id, project_name, agent_id, model_id,
                    date, month, user_messages, ai_messages,
                    input_tokens, output_tokens, cache_write_tokens, cache_read_tokens,
                    thoughts_tokens, tool_tokens, parsed_at
                ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,0,$12,$13,$14,$15)
                ON CONFLICT(uuid) DO UPDATE SET
                    project_id        = excluded.project_id,
                    project_name      = excluded.project_name,
                    model_id          = excluded.model_id,
                    date              = excluded.date,
                    month             = excluded.month,
                    user_messages     = excluded.user_messages,
                    ai_messages       = excluded.ai_messages,
                    input_tokens      = excluded.input_tokens,
                    output_tokens     = excluded.output_tokens,
                    cache_read_tokens = excluded.cache_read_tokens,
                    thoughts_tokens   = excluded.thoughts_tokens,
                    tool_tokens       = excluded.tool_tokens,
                    parsed_at         = excluded.parsed_at
                """,
                [
                    uuid, project_id, project_name, _AGENT_ID, model,
                    date_str, month_str, user_messages, ai_messages,
                    input_tokens, output_tokens, cache_read_tokens,
                    thoughts_tokens, tool_tokens, parsed_at,
                ],
            )
            sessions_upserted += 1

        return sessions_upserted
