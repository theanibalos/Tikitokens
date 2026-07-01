CREATE TABLE IF NOT EXISTS dashboard_projects (
    id           INTEGER PRIMARY KEY,
    project_id   TEXT    NOT NULL UNIQUE,
    project_name TEXT    NOT NULL DEFAULT ''
);
