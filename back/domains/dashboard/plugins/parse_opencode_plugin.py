import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
import aiosqlite
from pydantic import BaseModel
from core.base_plugin import BasePlugin

_AGENT_ID = "opencode"
_FALLBACK_MODEL = "opencode/unknown"
_FALLBACK_PROVIDER = "opencode"


class ParseOpencodeRequest(BaseModel):
    pass


class ParseOpencodeResponse(BaseModel):
    success: bool
    data: Optional[dict] = None
    error: Optional[str] = None


class ParseOpencodePlugin(BasePlugin):
    """
    Parses OpenCode's session history into dashboard_sessions/dashboard_projects.

    Unlike Claude/Gemini, OpenCode stores everything in one SQLite database
    (not per-session JSONL files) and the 'session' table already carries
    per-session token/cost aggregates — no manual line-by-line summation
    needed. A full reparse is one cheap read-only query, so there is no
    incremental per-project parse path: any 'dashboard.db_changed' event
    for this agent just re-runs the full parse.
    """

    def __init__(self, http, db, event_bus, logger, config, scheduler):
        self.http = http
        self.db = db
        self.bus = event_bus
        self.logger = logger
        self.config = config
        self.scheduler = scheduler

    async def on_boot(self):
        self.http.add_endpoint(
            "/api/parse/opencode", "POST", self.execute,
            tags=["Dashboard"],
            request_model=ParseOpencodeRequest,
            response_model=ParseOpencodeResponse,
        )
        await self.bus.subscribe("dashboard.db_changed", self._on_db_changed)
        self.scheduler.add_one_shot(
            datetime.now(timezone.utc),
            self._full_parse,
            job_id="parse_opencode_initial",
        )

    async def _on_db_changed(self, event):
        if event.payload.get("agent_id") != _AGENT_ID:
            return
        await self._full_parse()

    async def execute(self, data: dict, context=None):
        try:
            stats = await self._full_parse()
            return {"success": True, "data": stats}
        except Exception as e:
            self.logger.error(f"[ParseOpencode] Error: {e}")
            return {"success": False, "error": "Parse failed", "data": None}

    async def _load_prices(self) -> dict:
        # No provider filter: OpenCode is a multi-provider gateway, so a
        # given model id may already be priced under a different agent
        # (e.g. an Anthropic model run through OpenCode). model_id is the
        # dashboard_models primary key, so a global lookup is correct and
        # lets us reuse prices already known to the system.
        rows = await self.db.query(
            "SELECT id, input_price, output_price, cache_write_price, "
            "cache_read_price, thoughts_price, tool_price FROM dashboard_models",
            [],
        )
        return {row["id"]: row for row in rows}

    async def _resolve_prices(self, model_id: str, provider_id: str, prices_cache: dict) -> None:
        if model_id in prices_cache:
            return
        # Unlike Claude/Gemini (single provider, safe to borrow a sibling
        # model's price as a fallback estimate), OpenCode can point at any
        # provider — including free local models. Borrowing another
        # provider's price here could wildly overstate cost, so unknown
        # models are inserted at zero and flagged for the admin to price
        # manually via dashboard_models.
        await self.db.execute(
            """
            INSERT INTO dashboard_models (id, provider_id, input_price, output_price,
                cache_write_price, cache_read_price, thoughts_price, tool_price)
            VALUES ($1, $2, 0, 0, 0, 0, 0, 0)
            ON CONFLICT(id) DO NOTHING
            """,
            [model_id, provider_id],
        )
        self.logger.warning(
            f"[ParseOpencode] Unknown model '{model_id}' (provider '{provider_id}') "
            f"— inserted at zero price, set real pricing in dashboard_models"
        )
        prices_cache[model_id] = {
            "input_price": 0, "output_price": 0, "cache_write_price": 0,
            "cache_read_price": 0, "thoughts_price": 0, "tool_price": 0,
        }

    def _model_and_provider(self, raw_model: Optional[str]) -> tuple[str, str]:
        if not raw_model:
            return _FALLBACK_MODEL, _FALLBACK_PROVIDER
        try:
            parsed = json.loads(raw_model)
        except (json.JSONDecodeError, TypeError):
            return _FALLBACK_MODEL, _FALLBACK_PROVIDER
        model_id = parsed.get("id") or _FALLBACK_MODEL
        provider_id = parsed.get("providerID") or _FALLBACK_PROVIDER
        return model_id, provider_id

    def _project_id_and_name(self, directory: str, worktree: str, fallback: str) -> tuple[str, str]:
        # directory is the session's actual cwd — always populated by
        # OpenCode, even for sessions under the special "global" project —
        # so it's the most reliable cross-agent unification key (same role
        # as Claude's "cwd" and Gemini's ".project_root").
        root = directory or worktree or fallback
        parts = root.strip("/").split("/")
        name = "/".join(parts[-2:]) if len(parts) >= 2 else (parts[-1] if parts else root)
        return root, (name or root)

    async def _full_parse(self) -> dict:
        t0 = time.monotonic()
        db_path = Path(self.config.get("OPENCODE_DB_PATH", "~/.local/share/opencode/opencode.db")).expanduser()

        if not db_path.exists():
            self.logger.warning(f"[ParseOpencode] DB not found: {db_path}")
            return {"sessions_upserted": 0, "projects": 0, "duration_ms": 0.0}

        prices_cache = await self._load_prices()
        sessions_upserted = 0
        seen_project_ids: set[str] = set()

        try:
            async with aiosqlite.connect(f"file:{db_path}?mode=ro", uri=True) as src:
                src.row_factory = aiosqlite.Row

                cursor = await src.execute(
                    """
                    SELECT s.id, s.project_id, s.directory, s.model,
                           s.tokens_input, s.tokens_output, s.tokens_reasoning,
                           s.tokens_cache_read, s.tokens_cache_write, s.time_created,
                           p.worktree
                    FROM session s
                    LEFT JOIN project p ON p.id = s.project_id
                    """
                )
                session_rows = [dict(row) for row in await cursor.fetchall()]

                msg_cursor = await src.execute("SELECT session_id, data FROM message")
                message_counts: dict[str, dict[str, int]] = {}
                for row in await msg_cursor.fetchall():
                    session_id = row["session_id"]
                    try:
                        role = json.loads(row["data"]).get("role", "")
                    except (json.JSONDecodeError, TypeError):
                        role = ""
                    counts = message_counts.setdefault(session_id, {"user": 0, "assistant": 0})
                    if role in counts:
                        counts[role] += 1
        except Exception as e:
            self.logger.warning(f"[ParseOpencode] Could not read {db_path}: {e}")
            return {"sessions_upserted": 0, "projects": 0, "duration_ms": 0.0}

        for row in session_rows:
            counts = message_counts.get(row["id"], {"user": 0, "assistant": 0})
            user_messages = counts["user"]
            ai_messages = counts["assistant"]

            has_tokens = any([
                row["tokens_input"], row["tokens_output"], row["tokens_reasoning"],
                row["tokens_cache_read"], row["tokens_cache_write"],
            ])
            if not has_tokens and user_messages == 0 and ai_messages == 0:
                continue

            model_id, provider_id = self._model_and_provider(row["model"])
            project_id, project_name = self._project_id_and_name(
                row["directory"], row["worktree"], row["project_id"]
            )

            await self._resolve_prices(model_id, provider_id, prices_cache)

            time_created = row["time_created"] or 0
            dt = datetime.fromtimestamp(time_created / 1000, tz=timezone.utc) if time_created else datetime.now(timezone.utc)
            date_str = dt.strftime("%Y-%m-%d %H:%M")
            month_str = dt.strftime("%Y-%m")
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
                ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,0,$15)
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
                    thoughts_tokens    = excluded.thoughts_tokens,
                    parsed_at          = excluded.parsed_at
                """,
                [
                    row["id"], project_id, project_name, _AGENT_ID, model_id,
                    date_str, month_str, user_messages, ai_messages,
                    row["tokens_input"], row["tokens_output"], row["tokens_cache_write"],
                    row["tokens_cache_read"], row["tokens_reasoning"], parsed_at,
                ],
            )
            sessions_upserted += 1
            seen_project_ids.add(project_id)

        duration_ms = (time.monotonic() - t0) * 1000
        self.logger.info(
            f"[ParseOpencode] Done — {len(seen_project_ids)} projects, "
            f"{sessions_upserted} sessions in {duration_ms:.1f} ms"
        )
        return {
            "sessions_upserted": sessions_upserted,
            "projects": len(seen_project_ids),
            "duration_ms": round(duration_ms, 2),
        }
