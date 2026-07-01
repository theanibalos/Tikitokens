# Pending: Costs calculated at query time

## Context

Dashboard domain for tracking AI coding agent sessions (Claude Code, Gemini CLI, etc.).

**2 tables:**
- `dashboard_models` — model prices (USD per million tokens), configurable via `PUT /api/models/{id}`
- `dashboard_sessions` — normalized session data with token counts

**Current problem:** parsers pre-calculate and store costs in `dashboard_sessions`. If model prices change via the API, stored costs become stale.

**Decision:** remove all cost columns from `dashboard_sessions`. Parsers store tokens only. All query plugins calculate costs on-the-fly via JOIN with `dashboard_models`.

---

## Cost formula (works for all providers)

```sql
(s.input_tokens       / 1000000.0) * m.input_price      +
(s.output_tokens      / 1000000.0) * m.output_price      +
(s.cache_write_tokens / 1000000.0) * m.cache_write_price +
(s.cache_read_tokens  / 1000000.0) * m.cache_read_price  +
(s.thoughts_tokens    / 1000000.0) * m.thoughts_price    +
(s.tool_tokens        / 1000000.0) * m.tool_price
```

- Claude: `thoughts_price = 0`, `tool_price = 0` → those terms are 0 automatically
- Gemini: `cache_write_price = 0` → that term is 0 automatically

JOIN: `LEFT JOIN dashboard_models m ON m.id = s.model_id`

---

## Changes needed

### 1. `domains/dashboard/migrations/001_init.sql`

Remove these columns from `dashboard_sessions`:
```
input_cost, output_cost, cache_write_cost, cache_read_cost,
thoughts_cost, tool_cost, total_cost
```

### 2. `parse_claude_plugin.py` and `parse_gemini_plugin.py`

In `_parse_project_dir`:
- Remove all cost calculations (input_cost, output_cost, etc.)
- Remove cost fields from INSERT and ON CONFLICT UPDATE
- Keep `_resolve_prices` only to ensure unknown models are inserted into
  `dashboard_models` so the LEFT JOIN finds a row (without it, unknown models
  return NULL costs). But don't use the returned prices for anything.

### 3. `domains/dashboard/models/session.py`

Remove individual cost fields, keep only `total_cost: float` (computed at query time).

### 4. All query plugins — add LEFT JOIN and compute total_cost in SQL

**Cost expression to use everywhere:**
```sql
COALESCE(
    (s.input_tokens       / 1000000.0) * m.input_price      +
    (s.output_tokens      / 1000000.0) * m.output_price      +
    (s.cache_write_tokens / 1000000.0) * m.cache_write_price +
    (s.cache_read_tokens  / 1000000.0) * m.cache_read_price  +
    (s.thoughts_tokens    / 1000000.0) * m.thoughts_price    +
    (s.tool_tokens        / 1000000.0) * m.tool_price
, 0) AS total_cost
```

**list_sessions_plugin.py** — add JOIN, compute total_cost, remove individual cost fields from SessionListItem schema.

**get_session_plugin.py** — add JOIN, compute total_cost, remove individual cost fields from SessionDetail schema.

**list_projects_plugin.py** — GROUP BY query: add JOIN, SUM the cost expression for total_cost per project. Remove cost fields from ProjectOut schema.

**get_project_plugin.py** — header query + by_model query both need JOIN and computed cost. Remove cost fields from SessionOut schema.

**get_summary_plugin.py** — all 3 aggregate queries (global, by_provider, top_projects) need JOIN and SUM of the cost expression.

---

## Files to change

| File | Change |
|---|---|
| `migrations/001_init.sql` | Remove 7 cost columns from dashboard_sessions |
| `parse_claude_plugin.py` | Remove cost calc, keep _resolve_prices only for model existence |
| `parse_gemini_plugin.py` | Same |
| `models/session.py` | Remove individual cost fields, keep total_cost |
| `list_sessions_plugin.py` | LEFT JOIN + computed total_cost, update schema |
| `get_session_plugin.py` | LEFT JOIN + computed total_cost, update schema |
| `list_projects_plugin.py` | LEFT JOIN + computed total_cost in GROUP BY |
| `get_project_plugin.py` | LEFT JOIN in header + by_model queries |
| `get_summary_plugin.py` | LEFT JOIN in all 3 aggregate queries |

After all changes: delete `database.db` and restart (fresh migration without cost columns).
