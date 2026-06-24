-- SOC-PANIC PHP port — PostgreSQL schema
-- UUIDs are generated in PHP (Uuid::v4()), not via gen_random_uuid(), so no
-- extension privileges (pgcrypto) are required on the shared webspace.

CREATE TABLE IF NOT EXISTS cards (
    id                     TEXT PRIMARY KEY,
    category               TEXT NOT NULL,
    title                  TEXT NOT NULL,
    icon                   TEXT,
    cost                   INTEGER,
    text                   JSONB NOT NULL DEFAULT '[]',
    footer                 TEXT,
    card_type              TEXT,
    is_free_card           BOOLEAN NOT NULL DEFAULT FALSE,
    tool_class             TEXT,
    requires_target_stage  INTEGER,
    synergy_with           JSONB,
    dice_effect            JSONB,
    effect_type            TEXT,
    effect_value           TEXT,
    counter_type           TEXT,
    play_phase             TEXT,
    rarity                 TEXT,
    slug                   TEXT,
    requires_target        BOOLEAN NOT NULL DEFAULT FALSE,
    effects                JSONB DEFAULT '[]'
);
CREATE INDEX IF NOT EXISTS idx_cards_category ON cards(category);

CREATE TABLE IF NOT EXISTS cyrem_scenarios (
    id                 TEXT PRIMARY KEY,
    title              TEXT NOT NULL,
    icon               TEXT,
    card_type          TEXT,
    category           TEXT,
    scenario           JSONB NOT NULL DEFAULT '[]',
    learning_goals     JSONB NOT NULL DEFAULT '[]',
    team_actions       JSONB NOT NULL DEFAULT '[]',
    moderator_actions  JSONB NOT NULL DEFAULT '[]',
    injects            JSONB NOT NULL DEFAULT '[]',
    evaluation         JSONB NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS rooms (
    id                  UUID PRIMARY KEY,
    room_code           VARCHAR(6) UNIQUE NOT NULL,
    status              TEXT NOT NULL DEFAULT 'LOBBY',
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    host_player_id      UUID,
    active_scenario_id  TEXT REFERENCES cyrem_scenarios(id),
    cyrem_notes         TEXT,
    eval_checklist      JSONB DEFAULT '{}',
    paused              BOOLEAN NOT NULL DEFAULT FALSE,
    ai_difficulty       TEXT
);
CREATE INDEX IF NOT EXISTS idx_rooms_code ON rooms(room_code);

CREATE TABLE IF NOT EXISTS players (
    id              UUID PRIMARY KEY,
    room_id         UUID NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
    name            VARCHAR(20) NOT NULL,
    role            TEXT NOT NULL,
    token           TEXT NOT NULL UNIQUE,
    connected       BOOLEAN NOT NULL DEFAULT FALSE,
    ready           BOOLEAN NOT NULL DEFAULT FALSE,
    is_bot          BOOLEAN NOT NULL DEFAULT FALSE,
    bot_difficulty  TEXT,
    last_seen       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_players_room ON players(room_id);

CREATE TABLE IF NOT EXISTS game_states (
    id                   UUID PRIMARY KEY,
    room_id              UUID UNIQUE NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
    round_number         INTEGER NOT NULL DEFAULT 1,
    phase                TEXT NOT NULL DEFAULT 'SETUP',
    max_rounds           INTEGER NOT NULL DEFAULT 8,
    cost_multiplier      REAL NOT NULL DEFAULT 1.0,
    synergy_chain        JSONB DEFAULT '[]',
    winner               TEXT,
    win_reason           TEXT,
    apt_target_card_id   TEXT REFERENCES cards(id),
    apt_target_stage     INTEGER NOT NULL DEFAULT 0,
    apt_target_choices   JSONB,
    stats                JSONB DEFAULT '{}',
    current_turn         TEXT,
    version              BIGINT NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS player_game_states (
    id                UUID PRIMARY KEY,
    game_state_id     UUID NOT NULL REFERENCES game_states(id) ON DELETE CASCADE,
    player_id         UUID NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    points            INTEGER NOT NULL DEFAULT 0,
    hand              JSONB DEFAULT '[]',
    played_cards      JSONB DEFAULT '[]',
    active_effects    JSONB DEFAULT '[]',
    insider_card_id   TEXT REFERENCES cards(id),
    insider_triggered BOOLEAN NOT NULL DEFAULT FALSE,
    switched_to_apt   BOOLEAN NOT NULL DEFAULT FALSE,
    phase_ready       BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE(game_state_id, player_id)
);

CREATE TABLE IF NOT EXISTS decks (
    id             UUID PRIMARY KEY,
    game_state_id  UUID NOT NULL REFERENCES game_states(id) ON DELETE CASCADE,
    category       TEXT NOT NULL,
    card_ids       JSONB DEFAULT '[]',
    UNIQUE(game_state_id, category)
);

CREATE TABLE IF NOT EXISTS game_logs (
    id             UUID PRIMARY KEY,
    game_state_id  UUID NOT NULL REFERENCES game_states(id) ON DELETE CASCADE,
    "timestamp"    TIMESTAMPTZ NOT NULL DEFAULT now(),
    entry_type     TEXT NOT NULL,
    message        TEXT NOT NULL,
    visible_to     JSONB DEFAULT '[]'
);
CREATE INDEX IF NOT EXISTS idx_game_logs_state ON game_logs(game_state_id, "timestamp");

CREATE TABLE IF NOT EXISTS pending_actions (
    id             UUID PRIMARY KEY,
    game_state_id  UUID NOT NULL REFERENCES game_states(id) ON DELETE CASCADE,
    action_type    TEXT NOT NULL,
    data           JSONB DEFAULT '{}',
    expires_at     TIMESTAMPTZ,
    resolved       BOOLEAN NOT NULL DEFAULT FALSE
);
CREATE INDEX IF NOT EXISTS idx_pending_actions_state ON pending_actions(game_state_id, resolved);
