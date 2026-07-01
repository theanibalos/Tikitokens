CREATE TABLE IF NOT EXISTS dashboard_models (
    id                TEXT PRIMARY KEY,
    provider_id       TEXT NOT NULL,
    input_price       REAL NOT NULL DEFAULT 0,
    output_price      REAL NOT NULL DEFAULT 0,
    cache_write_price REAL NOT NULL DEFAULT 0,
    cache_read_price  REAL NOT NULL DEFAULT 0,
    thoughts_price    REAL NOT NULL DEFAULT 0,
    tool_price        REAL NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_dm_provider ON dashboard_models(provider_id);

-- Claude models (USD per million tokens)
INSERT INTO dashboard_models VALUES ('claude-fable-5',    'claude', 10.0,  50.0,  12.5,  1.0,  0, 0) ON CONFLICT(id) DO NOTHING;
INSERT INTO dashboard_models VALUES ('claude-opus-4-8',   'claude',  5.0,  25.0,   6.25, 0.5,  0, 0) ON CONFLICT(id) DO NOTHING;
INSERT INTO dashboard_models VALUES ('claude-sonnet-4-6', 'claude',  3.0,  15.0,   3.75, 0.3,  0, 0) ON CONFLICT(id) DO NOTHING;
INSERT INTO dashboard_models VALUES ('claude-haiku-4-5',  'claude',  1.0,   5.0,   1.25, 0.1,  0, 0) ON CONFLICT(id) DO NOTHING;

-- Gemini models (USD per million tokens)
-- cache_read_price = cached token price; thoughts_price = thinking tokens; tool_price = tool use
INSERT INTO dashboard_models VALUES ('gemini-3-flash-preview', 'gemini', 0.30, 2.50, 0, 0.075, 2.50, 0.30) ON CONFLICT(id) DO NOTHING;
INSERT INTO dashboard_models VALUES ('gemini-3.1-pro-preview', 'gemini', 1.25, 10.0, 0, 0.31,  10.0, 1.25) ON CONFLICT(id) DO NOTHING;

CREATE TABLE IF NOT EXISTS dashboard_sessions (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid               TEXT    NOT NULL UNIQUE,
    project_id         TEXT    NOT NULL,
    project_name       TEXT    NOT NULL,
    agent_id           TEXT    NOT NULL,
    model_id           TEXT    NOT NULL,
    date               TEXT    NOT NULL,
    month              TEXT    NOT NULL,
    user_messages      INTEGER NOT NULL DEFAULT 0,
    ai_messages        INTEGER NOT NULL DEFAULT 0,
    input_tokens       INTEGER NOT NULL DEFAULT 0,
    output_tokens      INTEGER NOT NULL DEFAULT 0,
    cache_write_tokens INTEGER NOT NULL DEFAULT 0,
    cache_read_tokens  INTEGER NOT NULL DEFAULT 0,
    thoughts_tokens    INTEGER NOT NULL DEFAULT 0,
    tool_tokens        INTEGER NOT NULL DEFAULT 0,
    parsed_at          TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ds_project ON dashboard_sessions(project_id);
CREATE INDEX IF NOT EXISTS idx_ds_agent   ON dashboard_sessions(agent_id);
CREATE INDEX IF NOT EXISTS idx_ds_model   ON dashboard_sessions(model_id);
CREATE INDEX IF NOT EXISTS idx_ds_month   ON dashboard_sessions(month);
