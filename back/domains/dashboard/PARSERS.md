# Parser Guide — Dashboard Domain

Un parser es un plugin que lee los archivos de sesión de un agente de IA, normaliza los datos y los inserta en `dashboard_sessions`. Es la única pieza que toca el formato propietario de cada herramienta — todo lo demás del dashboard lee de la misma tabla sin saber qué agente generó los datos.

---

## Contrato de normalización

Cada sesión debe insertarse con **todos** estos campos:

| Campo | Tipo | Descripción |
|---|---|---|
| `uuid` | TEXT UNIQUE | Identificador de la sesión (nombre del archivo .jsonl sin extensión) |
| `project_id` | TEXT | Nombre del directorio del proyecto |
| `project_name` | TEXT | Nombre legible del proyecto |
| `provider_id` | TEXT | Identificador del agente (`claude`, `gemini`, `agi`, …) |
| `model_id` | TEXT | Modelo usado (e.g. `claude-sonnet-4-6`) |
| `date` | TEXT | `YYYY-MM-DD HH:MM` — timestamp de la última actividad |
| `month` | TEXT | `YYYY-MM` — derivado de `date` |
| `user_messages` | INTEGER | Número de mensajes del usuario |
| `ai_messages` | INTEGER | Número de respuestas del agente |
| `input_tokens` | INTEGER | Tokens de entrada NO cacheados |
| `output_tokens` | INTEGER | Tokens de salida (incluye thinking en Claude) |
| `cache_write_tokens` | INTEGER | Tokens escritos al cache (0 si no aplica) |
| `cache_read_tokens` | INTEGER | Tokens leídos del cache (0 si no aplica) |
| `thoughts_tokens` | INTEGER | Tokens de thinking separados (0 si no aplica) |
| `tool_tokens` | INTEGER | Tokens de uso de herramientas (0 si no aplica) |
| `input_cost` | REAL | `input_tokens / 1_000_000 × input_price` |
| `output_cost` | REAL | `output_tokens / 1_000_000 × output_price` |
| `cache_write_cost` | REAL | `cache_write_tokens / 1_000_000 × cache_write_price` |
| `cache_read_cost` | REAL | `cache_read_tokens / 1_000_000 × cache_read_price` |
| `thoughts_cost` | REAL | `thoughts_tokens / 1_000_000 × thoughts_price` |
| `tool_cost` | REAL | `tool_tokens / 1_000_000 × tool_price` |
| `total_cost` | REAL | Suma de todos los costos |
| `parsed_at` | TEXT | ISO timestamp de cuando se parseó |

### Tokens por agente

| Token DB | Claude Code | Gemini CLI | Notas |
|---|---|---|---|
| `input_tokens` | `usage.input_tokens` | `tokens.input - tokens.cached` | Net non-cached |
| `output_tokens` | `usage.output_tokens` | `tokens.output` | Claude incluye thinking aquí |
| `cache_write_tokens` | `usage.cache_creation_input_tokens` | `0` | Gemini no escribe cache |
| `cache_read_tokens` | `usage.cache_read_input_tokens` | `tokens.cached` | |
| `thoughts_tokens` | `0` | `tokens.thoughts` | Claude no lo expone por separado |
| `tool_tokens` | `0` | `tokens.tool` | Claude solo reporta request counts |

---

## Precios

Los precios viven en `dashboard_models` (USD por millón de tokens). El parser los lee al inicio de cada parse — **no hardcodear precios en el plugin**.

```python
async def _load_prices(self) -> dict:
    rows = await self.db.query(
        "SELECT id, input_price, output_price, cache_write_price, "
        "cache_read_price, thoughts_price, tool_price "
        "FROM dashboard_models WHERE provider_id = $1",
        [_PROVIDER_ID],
    )
    return {row["id"]: row for row in rows}
```

Si aparece un modelo desconocido, insertar con precios del fallback y loggear warning:

```python
async def _resolve_prices(self, model_id: str, prices_cache: dict) -> dict:
    if model_id in prices_cache:
        return prices_cache[model_id]
    fallback = prices_cache.get(_FALLBACK_MODEL) or next(iter(prices_cache.values()), None)
    if fallback is None:
        return {"input_price": 0, "output_price": 0, ...}
    await self.db.execute(
        "INSERT INTO dashboard_models (id, provider_id, ...) VALUES (...) ON CONFLICT(id) DO NOTHING",
        [model_id, _PROVIDER_ID, ...],
    )
    self.logger.warning(f"Unknown model '{model_id}' — inserted with fallback prices")
    prices_cache[model_id] = fallback
    return fallback
```

Los precios se pueden actualizar vía `PUT /api/models/{id}` sin tocar código.

---

## Estructura del plugin

```
domains/dashboard/plugins/parse_{provider}_plugin.py
```

### Dependencias DI

```python
def __init__(self, http, db, event_bus, logger, config, scheduler):
```

### Ciclo de vida

```python
async def on_boot(self):
    # 1. Registrar endpoint HTTP para trigger manual
    self.http.add_endpoint("/api/parse/{provider}", "POST", self.execute, ...)

    # 2. Suscribirse a cambios de archivos
    await self.bus.subscribe("dashboard.file_changed", self._on_file_changed)

    # 3. Parse inicial diferido — el scheduler arranca DESPUÉS de las migraciones
    self.scheduler.add_one_shot(
        datetime.now(timezone.utc),
        self._full_parse,
        job_id="parse_{provider}_initial",
    )
```

### Evento file_changed

```python
async def _on_file_changed(self, event):
    # Filtrar por provider
    if event.payload.get("provider_id") != _PROVIDER_ID:
        return
    project_id = event.payload["project_id"]
    # Re-parsear solo ese proyecto
    await self._parse_project_dir(base_dir / project_id, await self._load_prices())
```

El evento `dashboard.file_changed` lo publica `FileWatcherPlugin` con:
```python
{"provider_id": "claude"|"gemini"|..., "project_id": "<dir_name>", "path": "<full_path>"}
```

---

## Template completo

```python
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from pydantic import BaseModel
from core.base_plugin import BasePlugin

_PROVIDER_ID = "mi_agente"          # único por parser
_PROVIDER_BASE_DIR = "~/.mi_agente/sessions"
_FALLBACK_MODEL = "mi_agente-model-default"


class ParseMiAgenteRequest(BaseModel):
    pass


class ParseMiAgenteResponse(BaseModel):
    success: bool
    data: Optional[dict] = None
    error: Optional[str] = None


class ParseMiAgentePlugin(BasePlugin):

    def __init__(self, http, db, event_bus, logger, config, scheduler):
        self.http = http
        self.db = db
        self.bus = event_bus
        self.logger = logger
        self.config = config
        self.scheduler = scheduler

    async def on_boot(self):
        self.http.add_endpoint(
            "/api/parse/mi_agente", "POST", self.execute,
            tags=["Dashboard"],
            request_model=ParseMiAgenteRequest,
            response_model=ParseMiAgenteResponse,
        )
        await self.bus.subscribe("dashboard.file_changed", self._on_file_changed)
        self.scheduler.add_one_shot(
            datetime.now(timezone.utc),
            self._full_parse,
            job_id="parse_mi_agente_initial",
        )

    async def _on_file_changed(self, event):
        if event.payload.get("provider_id") != _PROVIDER_ID:
            return
        project_id = event.payload.get("project_id", "")
        if not project_id:
            return
        base_dir = Path(self.config.get("MI_AGENTE_DIR", _PROVIDER_BASE_DIR)).expanduser()
        project_dir = base_dir / project_id
        if project_dir.exists():
            prices_cache = await self._load_prices()
            await self._parse_project_dir(project_dir, prices_cache)

    async def execute(self, data: dict, context=None):
        try:
            stats = await self._full_parse()
            return {"success": True, "data": stats}
        except Exception as e:
            self.logger.error(f"[ParseMiAgente] Error: {e}")
            return {"success": False, "error": "Parse failed", "data": None}

    async def _load_prices(self) -> dict:
        rows = await self.db.query(
            "SELECT id, input_price, output_price, cache_write_price, "
            "cache_read_price, thoughts_price, tool_price "
            "FROM dashboard_models WHERE provider_id = $1",
            [_PROVIDER_ID],
        )
        return {row["id"]: row for row in rows}

    async def _resolve_prices(self, model_id: str, prices_cache: dict) -> dict:
        if model_id in prices_cache:
            return prices_cache[model_id]
        fallback = prices_cache.get(_FALLBACK_MODEL) or next(iter(prices_cache.values()), None)
        if fallback is None:
            return {"input_price": 0, "output_price": 0, "cache_write_price": 0,
                    "cache_read_price": 0, "thoughts_price": 0, "tool_price": 0}
        await self.db.execute(
            """
            INSERT INTO dashboard_models
                (id, provider_id, input_price, output_price, cache_write_price,
                 cache_read_price, thoughts_price, tool_price)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            ON CONFLICT(id) DO NOTHING
            """,
            [model_id, _PROVIDER_ID,
             fallback["input_price"], fallback["output_price"],
             fallback["cache_write_price"], fallback["cache_read_price"],
             fallback["thoughts_price"], fallback["tool_price"]],
        )
        self.logger.warning(f"[ParseMiAgente] Unknown model '{model_id}' — inserted with fallback prices")
        prices_cache[model_id] = fallback
        return fallback

    async def _full_parse(self) -> dict:
        t0 = time.monotonic()
        base_dir = Path(self.config.get("MI_AGENTE_DIR", _PROVIDER_BASE_DIR)).expanduser()

        if not base_dir.exists():
            self.logger.warning(f"[ParseMiAgente] Directory not found: {base_dir}")
            return {"sessions_upserted": 0, "projects": 0, "duration_ms": 0.0}

        prices_cache = await self._load_prices()
        sessions_total = 0
        projects_total = 0

        for entry in base_dir.iterdir():
            if entry.is_dir():
                count = await self._parse_project_dir(entry, prices_cache)
                sessions_total += count
                projects_total += 1

        duration_ms = (time.monotonic() - t0) * 1000
        self.logger.info(f"[ParseMiAgente] Done — {projects_total} projects, {sessions_total} sessions in {duration_ms:.1f}ms")
        return {"sessions_upserted": sessions_total, "projects": projects_total, "duration_ms": round(duration_ms, 2)}

    async def _parse_project_dir(self, project_dir: Path, prices_cache: dict) -> int:
        project_id = project_dir.name
        project_name = project_dir.name  # personalizar según el formato del agente

        sessions_upserted = 0

        for jsonl_file in project_dir.glob("*.jsonl"):
            session_uuid = jsonl_file.stem

            # ── Leer y parsear el JSONL ──────────────────────────────────
            input_tokens = output_tokens = cache_write_tokens = cache_read_tokens = 0
            thoughts_tokens = tool_tokens = 0
            user_messages = ai_messages = 0
            model = _FALLBACK_MODEL
            timestamp = ""

            try:
                lines = jsonl_file.read_text(encoding="utf-8").splitlines()
            except Exception as e:
                self.logger.warning(f"[ParseMiAgente] Could not read {jsonl_file}: {e}")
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

                # ── Adaptar según el formato del agente ──────────────────
                # Ejemplo ficticio:
                line_type = line.get("type", "")
                if line_type == "human":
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

            # ── Calcular costos ──────────────────────────────────────────
            prices = await self._resolve_prices(model, prices_cache)
            input_cost       = (input_tokens       / 1_000_000) * prices["input_price"]
            output_cost      = (output_tokens      / 1_000_000) * prices["output_price"]
            cache_write_cost = (cache_write_tokens / 1_000_000) * prices["cache_write_price"]
            cache_read_cost  = (cache_read_tokens  / 1_000_000) * prices["cache_read_price"]
            thoughts_cost    = (thoughts_tokens    / 1_000_000) * prices["thoughts_price"]
            tool_cost        = (tool_tokens        / 1_000_000) * prices["tool_price"]
            total_cost = input_cost + output_cost + cache_write_cost + cache_read_cost + thoughts_cost + tool_cost

            # ── Derivar fecha y mes ──────────────────────────────────────
            try:
                dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00")) if timestamp else datetime.now(timezone.utc)
                date_str  = dt.strftime("%Y-%m-%d %H:%M")
                month_str = dt.strftime("%Y-%m")
            except Exception:
                now = datetime.now(timezone.utc)
                date_str  = now.strftime("%Y-%m-%d %H:%M")
                month_str = now.strftime("%Y-%m")

            parsed_at = datetime.now(timezone.utc).isoformat()

            # ── Upsert ───────────────────────────────────────────────────
            await self.db.execute(
                """
                INSERT INTO dashboard_sessions (
                    uuid, project_id, project_name, provider_id, model_id,
                    date, month, user_messages, ai_messages,
                    input_tokens, output_tokens, cache_write_tokens, cache_read_tokens,
                    thoughts_tokens, tool_tokens,
                    input_cost, output_cost, cache_write_cost, cache_read_cost,
                    thoughts_cost, tool_cost, total_cost, parsed_at
                ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20,$21,$22,$23)
                ON CONFLICT(uuid) DO UPDATE SET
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
                    tool_tokens        = excluded.tool_tokens,
                    input_cost         = excluded.input_cost,
                    output_cost        = excluded.output_cost,
                    cache_write_cost   = excluded.cache_write_cost,
                    cache_read_cost    = excluded.cache_read_cost,
                    thoughts_cost      = excluded.thoughts_cost,
                    tool_cost          = excluded.tool_cost,
                    total_cost         = excluded.total_cost,
                    parsed_at          = excluded.parsed_at
                """,
                [
                    session_uuid, project_id, project_name, _PROVIDER_ID, model,
                    date_str, month_str, user_messages, ai_messages,
                    input_tokens, output_tokens, cache_write_tokens, cache_read_tokens,
                    thoughts_tokens, tool_tokens,
                    input_cost, output_cost, cache_write_cost, cache_read_cost,
                    thoughts_cost, tool_cost, total_cost, parsed_at,
                ],
            )
            sessions_upserted += 1

        return sessions_upserted
```

---

## Providers conocidos

| `provider_id` | Herramienta | Directorio por defecto | Env var config | Parser |
|---|---|---|---|---|
| `claude` | Claude Code | `~/.claude/projects/` | `CLAUDE_PROJECTS_DIR` | `parse_claude_plugin.py` |
| `gemini` | Gemini CLI | `~/.gemini/tmp/` | `GEMINI_CHATS_DIR` | `parse_gemini_plugin.py` |
| `agi` | AGI / ??? | ??? | `AGI_DIR` | pendiente |

### Añadir precios de un nuevo provider

En `domains/dashboard/migrations/001_init.sql`, añadir al final:

```sql
INSERT INTO dashboard_models VALUES ('nuevo-model-id', 'nuevo_provider', input, output, cache_write, cache_read, thoughts, tool) ON CONFLICT(id) DO NOTHING;
```

O vía API una vez el servidor esté corriendo: `PUT /api/models/{id}`.

---

## Checklist para un parser nuevo

- [ ] `_PROVIDER_ID` único (string en minúsculas, sin espacios)
- [ ] `_FALLBACK_MODEL` existe en `dashboard_models`
- [ ] Precios sembrados en `001_init.sql`
- [ ] `provider_id` pasado al INSERT de sessions
- [ ] Tokens a 0 para los tipos que el agente no reporta
- [ ] `job_id` del one-shot único (`parse_{provider}_initial`)
- [ ] Env var de configuración del directorio base
- [ ] FileWatcher detectando el directorio (editar `file_watcher_plugin.py`)
