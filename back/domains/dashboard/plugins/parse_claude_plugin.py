import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from pydantic import BaseModel
from core.base_plugin import BasePlugin

_AGENT_ID = "claude-code"
_MODEL_PROVIDER = "claude"
_FALLBACK_MODEL = "claude-sonnet-4-6"


class ParseClaudeRequest(BaseModel):
    pass


class ParseClaudeResponse(BaseModel):
    success: bool
    data: Optional[dict] = None
    error: Optional[str] = None


class ParseClaudePlugin(BasePlugin):

    def __init__(self, http, db, event_bus, logger, config, scheduler):
        self.http = http
        self.db = db
        self.bus = event_bus
        self.logger = logger
        self.config = config
        self.scheduler = scheduler

    async def on_boot(self):
        self.http.add_endpoint(
            "/api/parse/claude", "POST", self.execute,
            tags=["Dashboard"],
            request_model=ParseClaudeRequest,
            response_model=ParseClaudeResponse,
        )
        await self.bus.subscribe("dashboard.file_changed", self._on_file_changed)
        self.scheduler.add_one_shot(
            datetime.now(timezone.utc),
            self._full_parse,
            job_id="parse_claude_initial",
        )

    async def _on_file_changed(self, event):
        if event.payload.get("agent_id") != _AGENT_ID:
            return
        projects_dir = Path(self.config.get("CLAUDE_PROJECTS_DIR", "~/.claude/projects")).expanduser()
        project_dir = projects_dir / event.payload["project_id"]
        prices_cache = await self._load_prices()
        await self._parse_project_dir(project_dir, prices_cache)

    async def execute(self, data: dict, context=None):
        try:
            stats = await self._full_parse()
            return {"success": True, "data": stats}
        except Exception as e:
            self.logger.error(f"[ParseClaude] Full parse failed: {e}")
            return {"success": False, "error": "Parse failed", "data": None}

    async def _load_prices(self) -> dict:
        rows = await self.db.query(
            "SELECT id, input_price, output_price, cache_write_price, cache_read_price "
            "FROM dashboard_models WHERE provider_id = $1",
            [_MODEL_PROVIDER],
        )
        return {row["id"]: row for row in rows}

    async def _full_parse(self) -> dict:
        t0 = time.monotonic()
        projects_dir = Path(self.config.get("CLAUDE_PROJECTS_DIR", "~/.claude/projects")).expanduser()

        if not projects_dir.exists():
            self.logger.warning(f"[ParseClaude] Projects dir not found: {projects_dir}")
            return {"sessions_upserted": 0, "projects": 0, "duration_ms": 0.0}

        prices_cache = await self._load_prices()
        sessions_total = 0
        projects_total = 0

        for entry in projects_dir.iterdir():
            if entry.is_dir():
                count = await self._parse_project_dir(entry, prices_cache)
                sessions_total += count
                projects_total += 1

        duration_ms = (time.monotonic() - t0) * 1000
        self.logger.info(
            f"[ParseClaude] Done — {projects_total} projects, "
            f"{sessions_total} sessions in {duration_ms:.1f} ms"
        )
        return {"sessions_upserted": sessions_total, "projects": projects_total, "duration_ms": round(duration_ms, 2)}

    async def _resolve_prices(self, model_id: str, prices_cache: dict) -> dict:
        if model_id in prices_cache:
            return prices_cache[model_id]
        fallback = prices_cache.get(_FALLBACK_MODEL) or next(iter(prices_cache.values()), None)
        if fallback is None:
            return {"input_price": 0, "output_price": 0, "cache_write_price": 0, "cache_read_price": 0}
        await self.db.execute(
            """
            INSERT INTO dashboard_models (id, provider_id, input_price, output_price,
                cache_write_price, cache_read_price, thoughts_price, tool_price)
            VALUES ($1, $2, $3, $4, $5, $6, 0, 0)
            ON CONFLICT(id) DO NOTHING
            """,
            [model_id, _MODEL_PROVIDER,
             fallback["input_price"], fallback["output_price"],
             fallback["cache_write_price"], fallback["cache_read_price"]],
        )
        self.logger.warning(f"[ParseClaude] Unknown model '{model_id}' — inserted with fallback prices")
        prices_cache[model_id] = fallback
        return fallback

    def _cwd_from_jsonl(self, jsonl_file: Path) -> str:
        """Return the first cwd found in the file, or empty string."""
        try:
            for raw_line in jsonl_file.read_text(encoding="utf-8").splitlines():
                try:
                    line = json.loads(raw_line)
                except json.JSONDecodeError:
                    continue
                cwd = line.get("cwd", "")
                if cwd:
                    return cwd
        except Exception:
            pass
        return ""

    async def _parse_project_dir(self, project_dir: Path, prices_cache: dict) -> int:
        # project_id is derived from the cwd stored inside the JSONL files.
        # This is the exact filesystem path Claude Code was running in, so it
        # matches Gemini's .project_root and unifies the same directory across agents.
        project_id = ""
        project_name = project_dir.name

        sessions_upserted = 0

        for jsonl_file in project_dir.glob("*.jsonl"):
            session_uuid = jsonl_file.stem

            # Resolve project_id from the first file that has a cwd.
            if not project_id:
                cwd = self._cwd_from_jsonl(jsonl_file)
                if cwd:
                    project_id = cwd
                    parts = cwd.strip("/").split("/")
                    project_name = "/".join(parts[-2:]) if len(parts) >= 2 else parts[-1]

            if not project_id:
                project_id = project_dir.name

            input_tokens = 0
            output_tokens = 0
            cache_write_tokens = 0
            cache_read_tokens = 0
            user_messages = 0
            ai_messages = 0
            model = _FALLBACK_MODEL
            timestamp = ""
            seen_msg_ids: set[str] = set()

            try:
                lines = jsonl_file.read_text(encoding="utf-8").splitlines()
            except Exception as e:
                self.logger.warning(f"[ParseClaude] Could not read {jsonl_file}: {e}")
                continue

            for raw_line in lines:
                try:
                    line = json.loads(raw_line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(line, dict):
                    continue

                line_type = line.get("type", "")
                if line_type == "user" and line.get("promptSource"):
                    # promptSource only exists on real user turns, not tool results
                    user_messages += 1
                elif line_type == "assistant":
                    msg = line.get("message") or {}
                    msg_id = msg.get("id", "")
                    if msg_id and msg_id in seen_msg_ids:
                        # Same API response split across multiple content-block entries;
                        # usage is repeated on each — count only once.
                        model = msg.get("model", model) or model
                        ts = line.get("timestamp", "")
                        if ts:
                            timestamp = ts
                        continue
                    if msg_id:
                        seen_msg_ids.add(msg_id)
                    ai_messages += 1
                    usage = msg.get("usage") or {}
                    input_tokens += usage.get("input_tokens", 0)
                    output_tokens += usage.get("output_tokens", 0)
                    cache_write_tokens += usage.get("cache_creation_input_tokens", 0)
                    cache_read_tokens += usage.get("cache_read_input_tokens", 0)
                    model = msg.get("model", model) or model
                    ts = line.get("timestamp", "")
                    if ts:
                        timestamp = ts

            if ai_messages == 0 and user_messages == 0:
                continue

            await self._resolve_prices(model, prices_cache)

            date = timestamp[:16] if len(timestamp) >= 16 else timestamp
            month = timestamp[:7] if len(timestamp) >= 7 else ""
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
                ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,0,0,$14)
                ON CONFLICT(uuid) DO UPDATE SET
                    project_id         = excluded.project_id,
                    project_name       = excluded.project_name,
                    model_id           = excluded.model_id,
                    date               = excluded.date,
                    month              = excluded.month,
                    user_messages      = excluded.user_messages,
                    ai_messages        = excluded.ai_messages,
                    input_tokens       = excluded.input_tokens,
                    output_tokens      = excluded.output_tokens,
                    cache_write_tokens = excluded.cache_write_tokens,
                    cache_read_tokens  = excluded.cache_read_tokens,
                    parsed_at          = excluded.parsed_at
                """,
                [
                    session_uuid, project_id, project_name, _AGENT_ID, model,
                    date, month, user_messages, ai_messages,
                    input_tokens, output_tokens, cache_write_tokens, cache_read_tokens,
                    parsed_at,
                ],
            )
            sessions_upserted += 1

        return sessions_upserted
