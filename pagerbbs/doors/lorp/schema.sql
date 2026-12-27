-- L.O.R.P. persistent world. One row per operator; NPCs share the table
-- (is_npc=1) so ghost operators and humans use identical combat/news/marriage
-- code paths. Idempotent.

CREATE TABLE IF NOT EXISTS lorp_operators (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER UNIQUE REFERENCES users(id) ON DELETE CASCADE,  -- NULL = NPC
    handle         TEXT NOT NULL,
    is_npc         INTEGER NOT NULL DEFAULT 0,
    class          TEXT NOT NULL DEFAULT 'R',   -- R / F / P
    personality    TEXT,
    level          INTEGER NOT NULL DEFAULT 1,
    xp             INTEGER NOT NULL DEFAULT 0,
    integrity      INTEGER NOT NULL DEFAULT 30,
    max_integrity  INTEGER NOT NULL DEFAULT 30,
    weapon_tier    INTEGER NOT NULL DEFAULT 1,
    armor_tier     INTEGER NOT NULL DEFAULT 1,
    creds_hand     INTEGER NOT NULL DEFAULT 0,
    creds_bank     INTEGER NOT NULL DEFAULT 0,
    zerodays       INTEGER NOT NULL DEFAULT 0,
    rapport        INTEGER NOT NULL DEFAULT 0,
    skill_red      INTEGER NOT NULL DEFAULT 0,
    skill_rf       INTEGER NOT NULL DEFAULT 0,
    skill_phreak   INTEGER NOT NULL DEFAULT 0,
    spouse_id      INTEGER,
    spouse_name    TEXT,
    forks          INTEGER NOT NULL DEFAULT 0,
    in_spirits     INTEGER NOT NULL DEFAULT 0,
    grid_left      INTEGER NOT NULL DEFAULT 6,
    pwn_left       INTEGER NOT NULL DEFAULT 2,
    alive          INTEGER NOT NULL DEFAULT 1,
    boss_kills     INTEGER NOT NULL DEFAULT 0,
    dj_used        INTEGER NOT NULL DEFAULT 0,
    flirt_used     INTEGER NOT NULL DEFAULT 0,
    offline_note   TEXT,
    last_reset     TEXT,
    created_at     TEXT NOT NULL,
    updated_at     TEXT
);

CREATE INDEX IF NOT EXISTS idx_lorp_rank ON lorp_operators(boss_kills DESC, level DESC, xp DESC);
CREATE INDEX IF NOT EXISTS idx_lorp_handle ON lorp_operators(handle COLLATE NOCASE);
