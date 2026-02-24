from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://socpanic:socpanic@localhost/socpanic"
    CARD_DATA_DIR: str = "/app/seed_data"
    SECRET_KEY: str = "change-me-in-production"

    MAX_ROUNDS: int = 8
    HAND_LIMIT: int = 7
    SOC_INCOME: int = 8
    APT_INCOME: int = 6
    SOC_STARTING_POINTS: int = 50
    APT_STARTING_POINTS: int = 20
    APT_INITIAL_HAND: int = 5
    SOC_LEAD_TOOLS: int = 3
    COUNTER_WINDOW_MS: int = 15000
    SYNERGY_BONUS: int = 15  # Bonus points for completing RECON→LATERAL→IMPACT chain

    # Player Limits
    MAX_SOC_PLAYERS: int = 4
    MAX_APT_PLAYERS: int = 1
    MAX_GM_PLAYERS: int = 1
    MAX_CYREM_PLAYERS: int = 1
    MAX_SPECTATOR_PLAYERS: int = 10

    SHOP_COSTS: dict = {
        "DEFENSE": 0,
        "TOOL": 0,
        "EVENT": 0,
        "MANAGEMENT": 0,
        "APT_TOOLS": 0,
        "INSIDER": 0,
    }

    model_config = {"env_prefix": "", "env_file": ".env"}


settings = Settings()
