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
    APT_STARTING_POINTS: int = 10
    APT_INITIAL_HAND: int = 5
    SOC_LEAD_TOOLS: int = 3
    COUNTER_WINDOW_MS: int = 15000
    SYNERGY_BONUS: int = 5  # Bonus points for completing RECON→LATERAL→IMPACT chain

    SHOP_COSTS: dict = {
        "DEFENSE": 5,
        "TOOL": 4,
        "EVENT": 3,
        "MANAGEMENT": 3,
        "APT_TOOLS": 4,
        "INSIDER": 4,
    }

    model_config = {"env_prefix": "", "env_file": ".env"}


settings = Settings()
