CREATE TABLE IF NOT EXISTS family_notes (
    id TEXT PRIMARY KEY,
    recipe TEXT NOT NULL,
    editor_digest TEXT NOT NULL,
    contributor TEXT NOT NULL,
    context TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (recipe, editor_digest)
);
