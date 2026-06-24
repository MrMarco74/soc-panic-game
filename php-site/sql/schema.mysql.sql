-- SOC-PANIC PHP port — MySQL/MariaDB fallback schema
-- Use only if pdo_pgsql is not available on the target webspace.
-- UUIDs are generated in PHP, stored as CHAR(36). JSON columns use the
-- native MySQL 5.7.8+/MariaDB 10.2.7+ JSON type. Timestamps are stored as
-- UTC DATETIME (MySQL has no tz-aware type).

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS cards (
    id                     VARCHAR(191) PRIMARY KEY,
    category               VARCHAR(64) NOT NULL,
    title                  VARCHAR(255) NOT NULL,
    icon                   VARCHAR(255),
    cost                   INT,
    text                   JSON NOT NULL,
    footer                 TEXT,
    card_type              VARCHAR(64),
    is_free_card           TINYINT(1) NOT NULL DEFAULT 0,
    tool_class             VARCHAR(32),
    requires_target_stage  INT,
    synergy_with           JSON,
    dice_effect            JSON,
    effect_type            VARCHAR(64),
    effect_value           VARCHAR(255),
    counter_type           VARCHAR(64),
    play_phase             VARCHAR(32),
    rarity                 VARCHAR(32),
    slug                   VARCHAR(191),
    requires_target        TINYINT(1) NOT NULL DEFAULT 0,
    effects                JSON,
    INDEX idx_cards_category (category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS cyrem_scenarios (
    id                 VARCHAR(191) PRIMARY KEY,
    title              VARCHAR(255) NOT NULL,
    icon               VARCHAR(255),
    card_type          VARCHAR(64),
    category           VARCHAR(64),
    scenario           JSON NOT NULL,
    learning_goals     JSON NOT NULL,
    team_actions       JSON NOT NULL,
    moderator_actions  JSON NOT NULL,
    injects            JSON NOT NULL,
    evaluation         JSON NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS rooms (
    id                  CHAR(36) PRIMARY KEY,
    room_code           VARCHAR(6) UNIQUE NOT NULL,
    status              VARCHAR(32) NOT NULL DEFAULT 'LOBBY',
    created_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    host_player_id      CHAR(36),
    active_scenario_id  VARCHAR(191),
    cyrem_notes         TEXT,
    eval_checklist      JSON,
    paused              TINYINT(1) NOT NULL DEFAULT 0,
    ai_difficulty       VARCHAR(32),
    INDEX idx_rooms_code (room_code),
    CONSTRAINT fk_rooms_scenario FOREIGN KEY (active_scenario_id) REFERENCES cyrem_scenarios(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS players (
    id              CHAR(36) PRIMARY KEY,
    room_id         CHAR(36) NOT NULL,
    name            VARCHAR(20) NOT NULL,
    role            VARCHAR(32) NOT NULL,
    token           VARCHAR(191) NOT NULL UNIQUE,
    connected       TINYINT(1) NOT NULL DEFAULT 0,
    ready           TINYINT(1) NOT NULL DEFAULT 0,
    is_bot          TINYINT(1) NOT NULL DEFAULT 0,
    bot_difficulty  VARCHAR(32),
    last_seen       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_players_room (room_id),
    CONSTRAINT fk_players_room FOREIGN KEY (room_id) REFERENCES rooms(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS game_states (
    id                   CHAR(36) PRIMARY KEY,
    room_id              CHAR(36) UNIQUE NOT NULL,
    round_number         INT NOT NULL DEFAULT 1,
    phase                VARCHAR(32) NOT NULL DEFAULT 'SETUP',
    max_rounds           INT NOT NULL DEFAULT 8,
    cost_multiplier      FLOAT NOT NULL DEFAULT 1.0,
    synergy_chain        JSON,
    winner               VARCHAR(32),
    win_reason           VARCHAR(64),
    apt_target_card_id   VARCHAR(191),
    apt_target_stage     INT NOT NULL DEFAULT 0,
    apt_target_choices   JSON,
    stats                JSON,
    current_turn         VARCHAR(32),
    version              BIGINT NOT NULL DEFAULT 1,
    CONSTRAINT fk_gs_room FOREIGN KEY (room_id) REFERENCES rooms(id) ON DELETE CASCADE,
    CONSTRAINT fk_gs_card FOREIGN KEY (apt_target_card_id) REFERENCES cards(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS player_game_states (
    id                CHAR(36) PRIMARY KEY,
    game_state_id     CHAR(36) NOT NULL,
    player_id         CHAR(36) NOT NULL,
    points            INT NOT NULL DEFAULT 0,
    hand              JSON,
    played_cards      JSON,
    active_effects    JSON,
    insider_card_id   VARCHAR(191),
    insider_triggered TINYINT(1) NOT NULL DEFAULT 0,
    switched_to_apt   TINYINT(1) NOT NULL DEFAULT 0,
    phase_ready       TINYINT(1) NOT NULL DEFAULT 0,
    UNIQUE KEY uq_game_player (game_state_id, player_id),
    CONSTRAINT fk_pgs_gs FOREIGN KEY (game_state_id) REFERENCES game_states(id) ON DELETE CASCADE,
    CONSTRAINT fk_pgs_player FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE CASCADE,
    CONSTRAINT fk_pgs_card FOREIGN KEY (insider_card_id) REFERENCES cards(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS decks (
    id             CHAR(36) PRIMARY KEY,
    game_state_id  CHAR(36) NOT NULL,
    category       VARCHAR(32) NOT NULL,
    card_ids       JSON,
    UNIQUE KEY uq_game_deck_category (game_state_id, category),
    CONSTRAINT fk_decks_gs FOREIGN KEY (game_state_id) REFERENCES game_states(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS game_logs (
    id             CHAR(36) PRIMARY KEY,
    game_state_id  CHAR(36) NOT NULL,
    `timestamp`    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    entry_type     VARCHAR(32) NOT NULL,
    message        TEXT NOT NULL,
    visible_to     JSON,
    INDEX idx_game_logs_state (game_state_id, `timestamp`),
    CONSTRAINT fk_logs_gs FOREIGN KEY (game_state_id) REFERENCES game_states(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS pending_actions (
    id             CHAR(36) PRIMARY KEY,
    game_state_id  CHAR(36) NOT NULL,
    action_type    VARCHAR(32) NOT NULL,
    data           JSON,
    expires_at     DATETIME,
    resolved       TINYINT(1) NOT NULL DEFAULT 0,
    INDEX idx_pending_actions_state (game_state_id, resolved),
    CONSTRAINT fk_pending_gs FOREIGN KEY (game_state_id) REFERENCES game_states(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
