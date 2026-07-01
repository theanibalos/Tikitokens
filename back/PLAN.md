# PLAN — AI Usage Dashboard v4

> Plan multi-agente. Cada sección es autocontenida.
> **Regla de oro**: no existen módulos compartidos. Todo el código vive dentro del plugin que lo usa.

---

## Flujo de datos

```
~/.claude/projects/**/*.jsonl
~/.gemini/tmp/*/chats/*.jsonl
         │
         ▼
  FileWatcherPlugin  ──▶  dashboard.file_changed  {provider_id, project_id, path}
                                    │
              ┌─────────────────────┴───────────────────────┐
         ParseClaudePlugin                         ParseGeminiPlugin
         Triggers:                                 Triggers:
           - on_boot (seed + full parse)             - on_boot (seed + full parse)
           - evento dashboard.file_changed           - evento dashboard.file_changed
           - POST /api/parse/claude                  - POST /api/parse/gemini
                    │                                         │
                    └───────────────┬─────────────────────────┘
                                    ▼
                 ┌──────────────────────────────────────┐
                 │  dashboard_providers                  │
                 │  dashboard_models  (con pricing)      │
                 │  dashboard_projects (totales cache)   │
                 │  dashboard_sessions (granular)        │
                 └──────────────────────────────────────┘
                                    │
     ┌──────────┬───────────────────┼──────────────────┬──────────────┐
     ▼          ▼                   ▼                  ▼              ▼
/api/providers /api/models  /api/projects  /api/projects/{id}  /api/sessions
                             /api/summary   /api/sessions/{uuid}
```

---

## Estructura del dominio

```
domains/dashboard/
├── __init__.py
├── models/
│   ├── provider.py       ← mirror de dashboard_providers
│   ├── model.py          ← mirror de dashboard_models
│   ├── project.py        ← mirror de dashboard_projects
│   └── session.py        ← mirror de dashboard_sessions
├── migrations/
│   ├── 001_providers.sql
│   ├── 002_models.sql
│   ├── 003_projects.sql
│   └── 004_sessions.sql
└── plugins/
    ├── file_watcher_plugin.py
    ├── parse_claude_plugin.py
    ├── parse_gemini_plugin.py
    ├── events_stream_plugin.py
    ├── get_summary_plugin.py
    ├── list_projects_plugin.py
    ├── get_project_plugin.py
    ├── list_sessions_plugin.py
    ├── get_session_plugin.py
    ├── list_models_plugin.py
    └── list_providers_plugin.py
```

---

## Modelos (mirrors de DB — solo campos, sin lógica)

### `models/provider.py`
```python
from pydantic import BaseModel

class DashboardProvider(BaseModel):
    id: str           # "claude" | "gemini"
    label: str        # "Claude Code" | "Gemini CLI"
    base_dir: str     # "~/.claude/projects"
    available: int    # 1 | 0
```

### `models/model.py`
```python
from pydantic import BaseModel

class DashboardModel(BaseModel):
    id: str           # "claude-sonnet-4-6"
    provider_id: str
    input_price: float
    output_price: float
    cache_write_price: float
    cache_read_price: float
    thoughts_price: float
    tool_price: float
```

### `models/project.py`
```python
from pydantic import BaseModel
from typing import Optional

class DashboardProject(BaseModel):
    id: str           # slug del directorio
    name: str
    path: Optional[str]
    provider_id: str
    session_count: int
    total_cost: float
    last_active: Optional[str]
    input_tokens: int
    output_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int
    thoughts_tokens: int
    tool_tokens: int
```

### `models/session.py`
```python
from pydantic import BaseModel

class DashboardSession(BaseModel):
    id: int
    uuid: str
    project_id: str
    model_id: str
    date: str
    month: str
    user_messages: int
    ai_messages: int
    input_tokens: int
    output_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int
    thoughts_tokens: int
    tool_tokens: int
    input_cost: float
    output_cost: float
    cache_write_cost: float
    cache_read_cost: float
    thoughts_cost: float
    tool_cost: float
    total_cost: float
    parsed_at: str
```

---

## Migraciones

### `001_providers.sql`
```sql
CREATE TABLE IF NOT EXISTS dashboard_providers (
    id        TEXT PRIMARY KEY,
    label     TEXT NOT NULL,
    base_dir  TEXT NOT NULL,
    available INTEGER NOT NULL DEFAULT 0
);
```

### `002_models.sql`
```sql
-- depends: dashboard/001_providers.sql
CREATE TABLE IF NOT EXISTS dashboard_models (
    id                TEXT PRIMARY KEY,
    provider_id       TEXT NOT NULL REFERENCES dashboard_providers(id),
    input_price       REAL NOT NULL DEFAULT 0,
    output_price      REAL NOT NULL DEFAULT 0,
    cache_write_price REAL NOT NULL DEFAULT 0,
    cache_read_price  REAL NOT NULL DEFAULT 0,
    thoughts_price    REAL NOT NULL DEFAULT 0,
    tool_price        REAL NOT NULL DEFAULT 0
);
```

### `003_projects.sql`
```sql
-- depends: dashboard/002_models.sql
CREATE TABLE IF NOT EXISTS dashboard_projects (
    id                 TEXT PRIMARY KEY,
    name               TEXT NOT NULL,
    path               TEXT,
    provider_id        TEXT NOT NULL REFERENCES dashboard_providers(id),
    session_count      INTEGER NOT NULL DEFAULT 0,
    total_cost         REAL    NOT NULL DEFAULT 0,
    last_active        TEXT,
    input_tokens       INTEGER NOT NULL DEFAULT 0,
    output_tokens      INTEGER NOT NULL DEFAULT 0,
    cache_write_tokens INTEGER NOT NULL DEFAULT 0,
    cache_read_tokens  INTEGER NOT NULL DEFAULT 0,
    thoughts_tokens    INTEGER NOT NULL DEFAULT 0,
    tool_tokens        INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_dp_provider ON dashboard_projects(provider_id);
```

### `004_sessions.sql`
```sql
-- depends: dashboard/003_projects.sql
CREATE TABLE IF NOT EXISTS dashboard_sessions (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid               TEXT NOT NULL UNIQUE,
    project_id         TEXT NOT NULL REFERENCES dashboard_projects(id),
    model_id           TEXT NOT NULL REFERENCES dashboard_models(id),
    date               TEXT NOT NULL,
    month              TEXT NOT NULL,
    user_messages      INTEGER NOT NULL DEFAULT 0,
    ai_messages        INTEGER NOT NULL DEFAULT 0,
    input_tokens       INTEGER NOT NULL DEFAULT 0,
    output_tokens      INTEGER NOT NULL DEFAULT 0,
    cache_write_tokens INTEGER NOT NULL DEFAULT 0,
    cache_read_tokens  INTEGER NOT NULL DEFAULT 0,
    thoughts_tokens    INTEGER NOT NULL DEFAULT 0,
    tool_tokens        INTEGER NOT NULL DEFAULT 0,
    input_cost         REAL NOT NULL DEFAULT 0,
    output_cost        REAL NOT NULL DEFAULT 0,
    cache_write_cost   REAL NOT NULL DEFAULT 0,
    cache_read_cost    REAL NOT NULL DEFAULT 0,
    thoughts_cost      REAL NOT NULL DEFAULT 0,
    tool_cost          REAL NOT NULL DEFAULT 0,
    total_cost         REAL NOT NULL DEFAULT 0,
    parsed_at          TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ds_project ON dashboard_sessions(project_id);
CREATE INDEX IF NOT EXISTS idx_ds_model   ON dashboard_sessions(model_id);
CREATE INDEX IF NOT EXISTS idx_ds_month   ON dashboard_sessions(month);
```

---

## Plugin `file_watcher_plugin.py`

**Clase**: `FileWatcherPlugin`
**DI**: `event_bus, logger, config`
**Dependencia**: `watchdog>=4.0.0` (añadir a `pyproject.toml`)

**on_boot**:
- Leer dirs: `CLAUDE_PROJECTS_DIR` (default `~/.claude/projects`), `GEMINI_CHATS_DIR` (default `~/.gemini/tmp`)
- Iniciar `watchdog.Observer` sobre ambos dirs (recursive, `*.jsonl`)
- En cada `FileCreatedEvent` / `FileModifiedEvent`:
  - Determinar `provider_id` por el path
  - Extraer `project_id` (primer segmento relativo al dir base)
  - Bridge thread→asyncio vía `loop.call_soon_threadsafe`
  - Publicar `dashboard.file_changed` con `{"provider_id": str, "project_id": str, "path": str}`

---

## Plugin `parse_claude_plugin.py`

**Clase**: `ParseClaudePlugin`
**DI**: `http, db, event_bus, logger, config`

**Datos inline** (pricing + paths — no existen en ningún otro archivo):
```python
_PROVIDER = {"id": "claude", "label": "Claude Code", "base_dir": "~/.claude/projects"}

_MODELS = {
    "claude-fable-5":    {"input": 10.0,  "output": 50.0,  "cache_write": 12.5,  "cache_read": 1.0},
    "claude-opus-4-8":   {"input":  5.0,  "output": 25.0,  "cache_write":  6.25, "cache_read": 0.5},
    "claude-sonnet-4-6": {"input":  3.0,  "output": 15.0,  "cache_write":  3.75, "cache_read": 0.3},
    "claude-haiku-4-5":  {"input":  1.0,  "output":  5.0,  "cache_write":  1.25, "cache_read": 0.1},
}
_FALLBACK_MODEL = "claude-sonnet-4-6"
# precios en USD por millón de tokens
```

**on_boot** (en este orden):
1. Registrar `POST /api/parse/claude`
2. Suscribirse a `dashboard.file_changed` (filtrar `event.payload["provider_id"] == "claude"`)
3. Seed DB: upsert provider + todos los modelos conocidos
4. `await self._full_parse()`

**Endpoint `POST /api/parse/claude`**:
```python
class ParseClaudeRequest(BaseModel):
    pass

class ParseClaudeResponse(BaseModel):
    success: bool
    data: Optional[dict] = None   # {"sessions_upserted": int, "projects": int, "duration_ms": float}
    error: Optional[str] = None
```

**Secuencia de upsert por sesión** (dentro de `_full_parse` y `_partial_parse`):

```
Para cada proyecto en ~/.claude/projects/:
  1. Upsert dashboard_providers  (idempotente — solo actualiza available)
  2. Upsert dashboard_models     (idempotente — inserta si modelo nuevo)
  3. Upsert dashboard_projects   (idempotente — inserta si proyecto nuevo)
  4. Por cada sesión (.jsonl):
     a. Parsear líneas type=="assistant", acumular tokens y costos
     b. Upsert dashboard_sessions ON CONFLICT(uuid) DO UPDATE
  5. Recalcular totales de dashboard_projects desde sessions:

     UPDATE dashboard_projects SET
         session_count      = (SELECT COUNT(*)        FROM dashboard_sessions WHERE project_id = $1),
         total_cost         = (SELECT COALESCE(SUM(total_cost), 0)         FROM dashboard_sessions WHERE project_id = $1),
         last_active        = (SELECT MAX(date)        FROM dashboard_sessions WHERE project_id = $1),
         input_tokens       = (SELECT COALESCE(SUM(input_tokens), 0)       FROM dashboard_sessions WHERE project_id = $1),
         output_tokens      = (SELECT COALESCE(SUM(output_tokens), 0)      FROM dashboard_sessions WHERE project_id = $1),
         cache_write_tokens = (SELECT COALESCE(SUM(cache_write_tokens), 0) FROM dashboard_sessions WHERE project_id = $1),
         cache_read_tokens  = (SELECT COALESCE(SUM(cache_read_tokens), 0)  FROM dashboard_sessions WHERE project_id = $1),
         thoughts_tokens    = 0,
         tool_tokens        = 0
     WHERE id = $1
```

**Lógica de parseo JSONL (inline)**:
- Fuente: `~/.claude/projects/` — cada subdir es un proyecto, cada `.jsonl` una sesión
- `uuid` = nombre del archivo sin extensión
- Iterar líneas; procesar solo `type == "assistant"`
- Extraer `message.usage.input_tokens`, `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`
- Extraer `message.model` (si no está en `_MODELS` → usar `_FALLBACK_MODEL`)
- `project_name`: segmento después de `/dev/` en el nombre del dir (decode `-` → `/`), sino último segmento
- `project_path`: decode completo del nombre del dir (`-` → `/`)

---

## Plugin `parse_gemini_plugin.py`

**Clase**: `ParseGeminiPlugin`
**DI**: `http, db, event_bus, logger, config`

**Datos inline**:
```python
_PROVIDER = {"id": "gemini", "label": "Gemini CLI", "base_dir": "~/.gemini/tmp"}

_MODELS = {
    "gemini-3-flash-preview":  {"input": 0.30, "cached": 0.075, "output": 2.50, "thoughts": 2.50, "tool": 0.30},
    "gemini-3.1-pro-preview":  {"input": 1.25, "cached": 0.31,  "output": 10.0, "thoughts": 10.0, "tool": 1.25},
}
_FALLBACK_MODEL = "gemini-3-flash-preview"
```

**on_boot**: igual estructura que Claude (seed → suscripción → full parse)

**Endpoint**: `POST /api/parse/gemini` (mismo schema que Claude)

**Fuente**: `~/.gemini/tmp/*/chats/*.jsonl`

**Mapeo de columnas** (las columnas no usadas quedan en 0):
```
input_tokens       ← tokens.input - tokens.cached
output_tokens      ← tokens.output
cache_read_tokens  ← tokens.cached
thoughts_tokens    ← tokens.thoughts
tool_tokens        ← tokens.tool
cache_write_tokens ← 0
```

**Costos**:
```
input_cost      = (input_tokens   / 1_000_000) * precio["input"]
output_cost     = (output_tokens  / 1_000_000) * precio["output"]
cache_read_cost = (cache_read_tokens / 1_000_000) * precio["cached"]
thoughts_cost   = (thoughts_tokens / 1_000_000) * precio["thoughts"]
tool_cost       = (tool_tokens    / 1_000_000) * precio["tool"]
```

`project_path` real: leer `~/.gemini/history/<name>/.project_root` si existe.

---

## Plugin `events_stream_plugin.py`

**Clase**: `EventsStreamPlugin`
**DI**: `http, event_bus, logger`
**Endpoint**: `GET /api/events` (SSE)

```python
async def _generator(self):
    queue = asyncio.Queue()

    async def on_change(event: EventEnvelope):
        await queue.put(event.payload)

    self.event_bus.subscribe("dashboard.file_changed", on_change)
    try:
        while True:
            try:
                payload = await asyncio.wait_for(queue.get(), timeout=30)
                yield f"event: update\ndata: {json.dumps(payload)}\n\n"
            except asyncio.TimeoutError:
                yield "event: ping\ndata: {}\n\n"
    finally:
        self.event_bus.unsubscribe("dashboard.file_changed", on_change)
```

---

## Plugins de consulta

Todos: **DI** = `http, db, logger`. Solo leen DB — sin parseo, sin acceso a disco.

---

### `list_providers_plugin.py` — `GET /api/providers`

```python
class ListProvidersRequest(BaseModel):
    month: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")
```

**Sin filtro de mes** → `SELECT * FROM dashboard_providers`  + `JOIN` a `dashboard_projects` para totales agregados.

**Con filtro de mes** → `GROUP BY provider_id` sobre `dashboard_sessions WHERE month = $1`.

```python
class ProviderOut(BaseModel):
    id: str; label: str; base_dir: str; available: bool
    project_count: int; session_count: int; total_cost: float
    models: list[str]; last_active: Optional[str]

class ListProvidersResponse(BaseModel):
    success: bool
    data: Optional[dict] = None   # {"providers": [ProviderOut]}
    error: Optional[str] = None
```

---

### `list_models_plugin.py` — `GET /api/models`

```python
class ListModelsRequest(BaseModel):
    provider_id: Optional[str] = Field(default=None, pattern="^(claude|gemini)$")
    month:       Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")
```

**SQL**:
```sql
SELECT
    m.id, m.provider_id,
    m.input_price, m.output_price, m.cache_write_price,
    m.cache_read_price, m.thoughts_price, m.tool_price,
    COUNT(s.id)                    AS session_count,
    COUNT(DISTINCT s.project_id)   AS project_count,
    COALESCE(SUM(s.total_cost), 0) AS total_cost,
    COALESCE(SUM(s.input_tokens), 0)  AS input_tokens,
    COALESCE(SUM(s.output_tokens), 0) AS output_tokens
FROM dashboard_models m
LEFT JOIN dashboard_sessions s
       ON s.model_id = m.id
      AND ($2 IS NULL OR s.month = $2)
WHERE ($1 IS NULL OR m.provider_id = $1)
GROUP BY m.id
ORDER BY total_cost DESC
```

```python
class ModelOut(BaseModel):
    id: str; provider_id: str
    pricing: dict   # input_price, output_price, etc.
    session_count: int; project_count: int; total_cost: float
    tokens: dict

class ListModelsResponse(BaseModel):
    success: bool
    data: Optional[dict] = None   # {"models": [ModelOut]}
    error: Optional[str] = None
```

---

### `list_projects_plugin.py` — `GET /api/projects`

```python
class ListProjectsRequest(BaseModel):
    provider_id: Optional[str] = Field(default=None, pattern="^(claude|gemini)$")
    month:       Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")
```

**Sin mes** → leer `dashboard_projects` directamente (totales precalculados):
```sql
SELECT p.*, pr.label AS provider_label
FROM dashboard_projects p
JOIN dashboard_providers pr ON pr.id = p.provider_id
WHERE ($1 IS NULL OR p.provider_id = $1)
ORDER BY p.total_cost DESC
```

**Con mes** → agregar desde `dashboard_sessions`:
```sql
SELECT
    p.id, p.name, p.path, p.provider_id, pr.label AS provider_label,
    COUNT(s.id) session_count, COALESCE(SUM(s.total_cost), 0) total_cost,
    MAX(s.date) last_active,
    COALESCE(SUM(s.input_tokens), 0)       input_tokens,
    COALESCE(SUM(s.output_tokens), 0)      output_tokens,
    COALESCE(SUM(s.cache_write_tokens), 0) cache_write_tokens,
    COALESCE(SUM(s.cache_read_tokens), 0)  cache_read_tokens,
    COALESCE(SUM(s.thoughts_tokens), 0)    thoughts_tokens,
    COALESCE(SUM(s.tool_tokens), 0)        tool_tokens
FROM dashboard_projects p
JOIN dashboard_providers pr ON pr.id = p.provider_id
LEFT JOIN dashboard_sessions s ON s.project_id = p.id AND s.month = $2
WHERE ($1 IS NULL OR p.provider_id = $1)
GROUP BY p.id ORDER BY total_cost DESC
```

```python
class ProjectOut(BaseModel):
    id: str; name: str; path: Optional[str]
    provider_id: str; provider_label: str
    session_count: int; total_cost: float; last_active: Optional[str]
    tokens: dict   # input, output, cache_write, cache_read, thoughts, tool

class ListProjectsResponse(BaseModel):
    success: bool
    data: Optional[dict] = None   # {"projects": [ProjectOut], "total": int}
    error: Optional[str] = None
```

---

### `get_project_plugin.py` — `GET /api/projects/{project_id}`

```python
class GetProjectRequest(BaseModel):
    project_id: str = Field(min_length=1)
    month: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")
```

**SQLs**:
1. `SELECT * FROM dashboard_projects WHERE id = $1` (metadata + totales base)
2. `SELECT * FROM dashboard_sessions WHERE project_id = $1 AND ($2 IS NULL OR month = $2) ORDER BY date DESC`
3. `SELECT DISTINCT month FROM dashboard_sessions WHERE project_id = $1 ORDER BY month DESC` (para el filtro de meses)

Retornar 404 si el proyecto no existe (`context.set_status(404)`).

```python
class SessionOut(BaseModel):
    uuid: str; date: str; month: str; model_id: str
    user_messages: int; ai_messages: int
    input_tokens: int; output_tokens: int
    cache_write_tokens: int; cache_read_tokens: int
    thoughts_tokens: int; tool_tokens: int
    input_cost: float; output_cost: float
    cache_write_cost: float; cache_read_cost: float
    thoughts_cost: float; tool_cost: float; total_cost: float

class GetProjectResponse(BaseModel):
    success: bool
    data: Optional[dict] = None
    # data = ProjectOut + {"sessions": [SessionOut], "available_months": [str]}
    error: Optional[str] = None
```

---

### `list_sessions_plugin.py` — `GET /api/sessions`

```python
class ListSessionsRequest(BaseModel):
    provider_id: Optional[str] = Field(default=None, pattern="^(claude|gemini)$")
    project_id:  Optional[str] = None
    month:       Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")
    model_id:    Optional[str] = None
    limit:       int           = Field(default=50, ge=1, le=500)
    offset:      int           = Field(default=0, ge=0)
```

**SQL**:
```sql
SELECT s.*, p.name AS project_name, p.provider_id
FROM dashboard_sessions s
JOIN dashboard_projects p ON p.id = s.project_id
WHERE ($1 IS NULL OR p.provider_id = $1)
  AND ($2 IS NULL OR s.project_id = $2)
  AND ($3 IS NULL OR s.month = $3)
  AND ($4 IS NULL OR s.model_id = $4)
ORDER BY s.date DESC
LIMIT $5 OFFSET $6
```

**Response**: lista de `SessionOut` (extendida con `project_name`, `provider_id`) + `{"total": int, "limit": int, "offset": int}`

---

### `get_session_plugin.py` — `GET /api/sessions/{uuid}`

```python
class GetSessionRequest(BaseModel):
    uuid: str = Field(min_length=1)
```

**SQL**:
```sql
SELECT s.*, p.name AS project_name, p.provider_id, p.path AS project_path,
       m.input_price, m.output_price
FROM dashboard_sessions s
JOIN dashboard_projects p ON p.id = s.project_id
JOIN dashboard_models   m ON m.id = s.model_id
WHERE s.uuid = $1
```

Retornar 404 si no existe. Response: `SessionOut` con campos del JOIN.

---

### `get_summary_plugin.py` — `GET /api/summary`

```python
class GetSummaryRequest(BaseModel):
    month: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")
```

**SQLs** (4 queries):
```sql
-- 1. Total global
SELECT COUNT(DISTINCT project_id) projects, COUNT(*) sessions,
       COALESCE(SUM(total_cost), 0) cost,
       COALESCE(SUM(input_tokens), 0) input_tokens,
       COALESCE(SUM(output_tokens), 0) output_tokens
FROM dashboard_sessions
WHERE ($1 IS NULL OR month = $1)

-- 2. Por proveedor (mismo WHERE + JOIN dashboard_projects + GROUP BY provider_id)

-- 3. Top 5 proyectos por costo
SELECT p.id, p.name, p.provider_id, COALESCE(SUM(s.total_cost), 0) cost
FROM dashboard_projects p
JOIN dashboard_sessions s ON s.project_id = p.id
WHERE ($1 IS NULL OR s.month = $1)
GROUP BY p.id ORDER BY cost DESC LIMIT 5

-- 4. Meses disponibles
SELECT DISTINCT month FROM dashboard_sessions ORDER BY month DESC
```

```python
class GetSummaryResponse(BaseModel):
    success: bool
    data: Optional[dict] = None
    # {
    #   "total": {"projects": int, "sessions": int, "cost": float, "tokens": dict},
    #   "by_provider": {"claude": {...}, "gemini": {...}},
    #   "top_projects": [...],
    #   "available_months": [str],
    #   "generated_at": str
    # }
    error: Optional[str] = None
```

---

## Dependencias

```toml
# pyproject.toml — añadir:
watchdog = ">=4.0.0"
```

---

## Tabla resumen

| Plugin | Tipo | Endpoint | Escribe en | Lee de |
|---|---|---|---|---|
| `FileWatcherPlugin` | Background | — | event_bus | disco |
| `ParseClaudePlugin` | Ingesta | `POST /api/parse/claude` | providers + models + projects + sessions | disco |
| `ParseGeminiPlugin` | Ingesta | `POST /api/parse/gemini` | providers + models + projects + sessions | disco |
| `EventsStreamPlugin` | SSE | `GET /api/events` | — | event_bus |
| `ListProvidersPlugin` | Consulta | `GET /api/providers` | — | providers + sessions |
| `ListModelsPlugin` | Consulta | `GET /api/models` | — | models + sessions |
| `ListProjectsPlugin` | Consulta | `GET /api/projects` | — | projects (+ sessions si hay mes) |
| `GetProjectPlugin` | Consulta | `GET /api/projects/{project_id}` | — | projects + sessions |
| `ListSessionsPlugin` | Consulta | `GET /api/sessions` | — | sessions + projects |
| `GetSessionPlugin` | Consulta | `GET /api/sessions/{uuid}` | — | sessions + projects + models |
| `GetSummaryPlugin` | Consulta | `GET /api/summary` | — | sessions + projects |

---

## Orden de construcción

```
Fase 1 (paralelo):
  Agent A → models/ (4 archivos) + migrations/ (4 archivos)
  Agent B → file_watcher_plugin.py

Fase 2 (paralelo, depende Fase 1):
  Agent C → parse_claude_plugin.py
  Agent D → parse_gemini_plugin.py

Fase 3 (paralelo, depende Fase 2):
  Agent E → list_projects_plugin.py + get_project_plugin.py
  Agent F → list_sessions_plugin.py + get_session_plugin.py
  Agent G → list_models_plugin.py + list_providers_plugin.py + get_summary_plugin.py
  Agent H → events_stream_plugin.py
```

---

## Checklist de validación

### Ingesta
- [ ] `POST /api/parse/claude` → providers, models, projects y sessions en DB
- [ ] `POST /api/parse/gemini` → ídem
- [ ] Re-parseo es idempotente (upserts por pk/uuid)
- [ ] Totales de `dashboard_projects` se recalculan desde sessions en cada parseo
- [ ] Modelo desconocido → usa fallback, no explota
- [ ] Modificar `.jsonl` → watcher → evento → re-parse parcial del proyecto

### Consultas
- [ ] `GET /api/providers` retorna claude y gemini con `available: true/false` y totales
- [ ] `GET /api/models` retorna modelos con pricing y stats de uso
- [ ] `GET /api/summary` retorna totales globales, por proveedor, top 5 y meses
- [ ] `GET /api/projects` sin filtro usa totales precalculados de `dashboard_projects`
- [ ] `GET /api/projects?month=2026-06` agrega desde sessions
- [ ] `GET /api/projects/{id}` retorna proyecto + sesiones + meses disponibles
- [ ] `GET /api/projects/{id_inexistente}` → 404
- [ ] `GET /api/sessions` con todos los filtros combinados
- [ ] `GET /api/sessions/{uuid}` retorna sesión con datos del JOIN
- [ ] `GET /api/sessions/{uuid_inexistente}` → 404

### SSE
- [ ] `GET /api/events` abre stream sin cerrar
- [ ] Cada 30s llega `event: ping`
- [ ] Al modificar un `.jsonl` llega `event: update` con provider_id y project_id
