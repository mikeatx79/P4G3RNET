-- Core BBS schema. Idempotent (CREATE ... IF NOT EXISTS) so it can be applied
-- on every startup. Door games apply their own schema files on top of this.

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    handle        TEXT NOT NULL UNIQUE COLLATE NOCASE,
    pw_hash       TEXT,                 -- hex; NULL if key-only account
    pw_salt       TEXT,                 -- hex
    real_name     TEXT,
    is_sysop      INTEGER NOT NULL DEFAULT 0,
    -- terminal preferences
    charset       TEXT NOT NULL DEFAULT 'utf-8',   -- 'utf-8' | 'cp437' | 'ascii'
    width         INTEGER NOT NULL DEFAULT 80,
    height        INTEGER NOT NULL DEFAULT 24,
    use_color     INTEGER NOT NULL DEFAULT 1,
    tagline       TEXT,
    -- bookkeeping
    created_at    TEXT NOT NULL,
    last_login    TEXT,
    logins        INTEGER NOT NULL DEFAULT 0
);

-- SSH public keys for passwordless login (great for the Pager).
CREATE TABLE IF NOT EXISTS user_keys (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    algo       TEXT NOT NULL,           -- e.g. 'ssh-ed25519'
    keydata    TEXT NOT NULL,           -- base64 body of the public key
    comment    TEXT,
    added_at   TEXT NOT NULL,
    UNIQUE(algo, keydata)
);

-- Inter-user mail.
CREATE TABLE IF NOT EXISTS mail (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    from_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    to_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject    TEXT NOT NULL DEFAULT '',
    body       TEXT NOT NULL DEFAULT '',
    sent_at    TEXT NOT NULL,
    read_at    TEXT
);
CREATE INDEX IF NOT EXISTS idx_mail_to ON mail(to_id, read_at);

-- Automated daily news bulletin (system + game events).
CREATE TABLE IF NOT EXISTS news (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    day        TEXT NOT NULL,           -- YYYY-MM-DD (local)
    category   TEXT NOT NULL DEFAULT 'system',
    message    TEXT NOT NULL,           -- may contain pipe color codes
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_news_day ON news(day);

-- The one-liner wall.
CREATE TABLE IF NOT EXISTS oneliners (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    handle     TEXT NOT NULL,           -- denormalized for display
    message    TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- Generic key/value store (scheduler bookkeeping, feature flags, etc.).
CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT
);

-- Public message boards (forums). Areas hold threaded messages.
CREATE TABLE IF NOT EXISTS message_areas (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    tag         TEXT NOT NULL UNIQUE,     -- short id, e.g. 'general'
    name        TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    sort        INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    area_id    INTEGER NOT NULL REFERENCES message_areas(id) ON DELETE CASCADE,
    user_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    handle     TEXT NOT NULL,             -- denormalized author for display
    subject    TEXT NOT NULL DEFAULT '',
    body       TEXT NOT NULL DEFAULT '',
    reply_to   INTEGER REFERENCES messages(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_area ON messages(area_id, id);

-- Sysop bulletins (static announcements shown at logon).
CREATE TABLE IF NOT EXISTS bulletins (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    body       TEXT NOT NULL,
    author     TEXT NOT NULL DEFAULT 'sysop',
    created_at TEXT NOT NULL
);

-- The Payload Library — the classic "file area", reimagined for sharing Pager
-- payloads (text/bash + DuckyScript, small enough to live in the DB).
CREATE TABLE IF NOT EXISTS payloads (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    handle      TEXT NOT NULL,
    name        TEXT NOT NULL,
    category    TEXT NOT NULL DEFAULT 'general',
    description TEXT NOT NULL DEFAULT '',
    body        TEXT NOT NULL,
    downloads   INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_payloads_cat ON payloads(category, id);

-- The BBS network directory — other Pager BBSes users can "travel" to.
CREATE TABLE IF NOT EXISTS bbs_directory (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    host        TEXT NOT NULL,
    port        INTEGER NOT NULL DEFAULT 2323,
    ssh_port    INTEGER,
    description TEXT NOT NULL DEFAULT '',
    added_by    TEXT,
    created_at  TEXT NOT NULL,
    UNIQUE(host, port)
);
