# Añadir un Parser para un Nuevo Agente

Guía para integrar un nuevo agente de IA (Cursor, Copilot, GPT, etc.) en el dashboard de tokens.

---

## Qué hace un parser

Un parser es un plugin en `domains/dashboard/plugins/` que:

1. Lee archivos JSONL del agente en el sistema de archivos.
2. Extrae tokens, mensajes y modelo por sesión.
3. Guarda los resultados en `dashboard_sessions` y `dashboard_projects`.
4. Reacciona en tiempo real a cambios en archivos vía el event bus.

---

## Archivos a tocar

| Archivo | Qué hacer |
|---|---|
| `domains/dashboard/plugins/parse_{agente}_plugin.py` | Crear (nuevo) |
| `domains/dashboard/plugins/file_watcher_plugin.py` | Añadir el directorio del agente |
| `dashboard_models` (tabla en DB) | Insertar precios del nuevo proveedor |

---

## Paso 1 — Crear el plugin

**Ubicación**: `domains/dashboard/plugins/parse_{agente}_plugin.py`

```python
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from pydantic import BaseModel
from core.base_plugin import BasePlugin

# ── Constantes del agente ──────────────────────────────────────────────────
_AGENT_ID      = "nombre-del-agente"   # debe coincidir con el agent_id del FileWatcher
_MODEL_PROVIDER = "proveedor"          # filtra precios en dashboard_models
_FALLBACK_MODEL = "modelo-default"     # modelo a usar si no se detecta en el JSONL


class ParseNuevoAgenteRequest(BaseModel):
    pass


class ParseNuevoAgenteResponse(BaseModel):
    success: bool
    data: Optional[dict] = None
    error: Optional[str] = None


class ParseNuevoAgentePlugin(BasePlugin):

    def __init__(self, http, db, event_bus, logger, config, scheduler):
        self.http = http
        self.db = db
        self.bus = event_bus
        self.logger = logger
        self.config = config
        self.scheduler = scheduler

    async def on_boot(self):
        self.http.add_endpoint(
            "/api/parse/nuevo-agente", "POST", self.execute,
            tags=["Dashboard"],
            request_model=ParseNuevoAgenteRequest,
            response_model=ParseNuevoAgenteResponse,
        )
        await self.bus.subscribe("dashboard.file_changed", self._on_file_changed)
        self.scheduler.add_one_shot(
            datetime.now(timezone.utc),
            self._full_parse,
            job_id="parse_nuevo_agente_initial",
        )

    async def _on_file_changed(self, event):
        # Ignorar eventos de otros agentes
        if event.payload.get("agent_id") != _AGENT_ID:
            return
        base_dir = Path(self.config.get("NUEVO_AGENTE_DIR", "~/.nuevo-agente")).expanduser()
        project_id = event.payload.get("project_id", "")
        if project_id:
            project_dir = base_dir / project_id
            if project_dir.exists():
                prices_cache = await self._load_prices()
                await self._parse_project_dir(project_dir, prices_cache)

    async def execute(self, data: dict, context=None):
        try:
            stats = await self._full_parse()
            return {"success": True, "data": stats}
        except Exception as e:
            self.logger.error(f"[ParseNuevoAgente] Error: {e}")
            return {"success": False, "error": "Parse failed", "data": None}

    async def _load_prices(self) -> dict:
        rows = await self.db.query(
            "SELECT id, input_price, output_price, cache_read_price, thoughts_price, tool_price "
            "FROM dashboard_models WHERE provider_id = $1",
            [_MODEL_PROVIDER],
        )
        return {row["id"]: row for row in rows}

    async def _full_parse(self) -> dict:
        base_dir = Path(self.config.get("NUEVO_AGENTE_DIR", "~/.nuevo-agente")).expanduser()

        if not base_dir.exists():
            self.logger.warning(f"[ParseNuevoAgente] Directory not found: {base_dir}")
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
        self.logger.info(
            f"[ParseNuevoAgente] {projects} projects, {sessions_upserted} sessions "
            f"in {duration_ms:.1f}ms"
        )
        return {"sessions_upserted": sessions_upserted, "projects": projects, "duration_ms": round(duration_ms, 2)}

    async def _resolve_prices(self, model_id: str, prices_cache: dict) -> None:
        if model_id in prices_cache:
            return
        fallback = prices_cache.get(_FALLBACK_MODEL) or next(iter(prices_cache.values()), None)
        if fallback is None:
            prices_cache[model_id] = {"input_price": 0, "output_price": 0, "cache_read_price": 0, "thoughts_price": 0, "tool_price": 0}
            return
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
        self.logger.warning(f"[ParseNuevoAgente] Unknown model '{model_id}' — inserted with fallback prices")
        prices_cache[model_id] = fallback

    async def _parse_project_dir(self, project_dir: Path, prices_cache: dict) -> int:
        # ── Resolución de project_id ───────────────────────────────────────
        # IMPORTANTE: project_id DEBE ser la ruta absoluta del directorio de
        # trabajo del usuario (e.g. /home/user/mis-proyectos/app).
        # Esto unifica el mismo directorio entre Claude, Gemini y otros agentes.
        #
        # Estrategias comunes:
        #   - Claude: lee el campo "cwd" del primer JSONL con ese campo.
        #   - Gemini: lee el archivo .project_root en ~/.gemini/history/{id}/.
        #   - Otros: busca cualquier metadato del agente que contenga la ruta real.
        #
        # Si el agente no guarda la ruta real, usa project_dir.name como fallback
        # (las sesiones no se unificarán entre agentes, pero funcionarán igual).
        project_id = project_dir.name   # fallback
        project_name = project_dir.name

        # TODO: resolver project_id desde los archivos del agente
        # Ejemplo:
        # meta_file = project_dir / ".project_root"
        # if meta_file.exists():
        #     root = meta_file.read_text().strip()
        #     if root:
        #         project_id = root
        #         parts = root.strip("/").split("/")
        #         project_name = "/".join(parts[-2:]) if len(parts) >= 2 else parts[-1]

        sessions_upserted = 0

        for jsonl_file in project_dir.glob("*.jsonl"):
            uuid = jsonl_file.stem

            # ── Contadores por sesión ──────────────────────────────────────
            input_tokens    = 0
            output_tokens   = 0
            cache_read_tokens = 0
            thoughts_tokens = 0
            tool_tokens     = 0
            user_messages   = 0
            ai_messages     = 0
            model     = _FALLBACK_MODEL
            timestamp = ""

            try:
                lines = jsonl_file.read_text(encoding="utf-8").splitlines()
            except Exception as e:
                self.logger.warning(f"[ParseNuevoAgente] Could not read {jsonl_file}: {e}")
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

                # ── Adaptar este bloque al formato JSONL del agente ────────
                line_type = line.get("type", "")
                if line_type == "user":
                    user_messages += 1
                elif line_type == "assistant":
                    ai_messages += 1
                    usage = line.get("usage") or {}
                    input_tokens  += usage.get("input_tokens", 0)
                    output_tokens += usage.get("output_tokens", 0)
                    model = line.get("model", model) or model
                    ts = line.get("timestamp", "")
                    if ts:
                        timestamp = ts
                # ──────────────────────────────────────────────────────────

            if ai_messages == 0 and user_messages == 0:
                continue

            await self._resolve_prices(model, prices_cache)

            try:
                dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00")) if timestamp else datetime.now(timezone.utc)
                date_str  = dt.strftime("%Y-%m-%d %H:%M")
                month_str = dt.strftime("%Y-%m")
            except Exception:
                now = datetime.now(timezone.utc)
                date_str  = now.strftime("%Y-%m-%d %H:%M")
                month_str = now.strftime("%Y-%m")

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
```

---

## Paso 2 — Registrar el directorio en FileWatcher

Edita `domains/dashboard/plugins/file_watcher_plugin.py`, línea ~33.

Añade una entrada en la lista `dirs_to_watch`:

```python
# Antes
for directory, agent_id in [(claude_dir, "claude-code"), (gemini_dir, "gemini-cli")]:

# Después
nuevo_dir = Path(
    self.config.get("NUEVO_AGENTE_DIR", "~/.nuevo-agente")
).expanduser()

for directory, agent_id in [
    (claude_dir,  "claude-code"),
    (gemini_dir,  "gemini-cli"),
    (nuevo_dir,   "nombre-del-agente"),   # ← añadir
]:
```

El `agent_id` aquí debe ser idéntico al `_AGENT_ID` del plugin.

---

## Paso 3 — Insertar precios del proveedor en la DB

Añade los modelos del nuevo proveedor a `dashboard_models`. La columna `provider_id` es la que usa `_load_prices()` para filtrar.

Ejecuta esto en la DB (o añade una migración SQL):

```sql
INSERT INTO dashboard_models (id, provider_id, input_price, output_price,
    cache_write_price, cache_read_price, thoughts_price, tool_price)
VALUES
    ('modelo-fast',  'proveedor', 0.10, 0.40, 0, 0, 0, 0),
    ('modelo-pro',   'proveedor', 0.50, 1.50, 0, 0, 0, 0)
ON CONFLICT(id) DO NOTHING;
```

Los precios son en USD por millón de tokens.

---

## Clave: resolución de `project_id`

El `project_id` es la ruta absoluta del directorio de trabajo del usuario (ej. `/home/user/mi-app`). **Esto es lo que unifica el mismo proyecto entre agentes distintos** — si Claude y el nuevo agente trabajan en el mismo directorio, sus sesiones se agrupan bajo el mismo proyecto en el dashboard.

| Agente | Dónde está la ruta real |
|---|---|
| Claude Code | Campo `"cwd"` en las primeras líneas del JSONL |
| Gemini CLI | Archivo `~/.gemini/history/{id}/.project_root` |
| Nuevo agente | Buscar en metadatos, archivos de configuración, o primeras líneas del JSONL |

Si el agente no expone la ruta real, usa el nombre del directorio como `project_id`. El dashboard funcionará correctamente; solo las sesiones de ese agente no se unificarán con las de otros.

---

## Checklist

- [ ] `_AGENT_ID` es único y coincide entre el plugin y el FileWatcher
- [ ] `_MODEL_PROVIDER` coincide con el `provider_id` en `dashboard_models`
- [ ] El bloque de parse JSONL extrae correctamente `user_messages`, `ai_messages` y tokens
- [ ] `project_id` se resuelve a la ruta real del filesystem cuando es posible
- [ ] El directorio está registrado en `FileWatcherPlugin`
- [ ] Los precios del proveedor están en `dashboard_models`
- [ ] `uv run main.py` arranca sin errores
