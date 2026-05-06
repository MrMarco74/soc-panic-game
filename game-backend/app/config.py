from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://socpanic:socpanic@localhost/socpanic"
    CARD_DATA_DIR: str = "/app/seed_data"
    SECRET_KEY: str = "change-me-in-production"

    MAX_ROUNDS: int = 8
    HAND_LIMIT: int = 7
    MAX_BUYS_PER_ROUND: int = 3
    SOC_INCOME: int = 8
    APT_INCOME: int = 6
    SOC_STARTING_POINTS: int = 100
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
    MAX_LLM_PLAYERS: int = 1
    MAX_SOC_LLM_PLAYERS: int = 1
    MAX_APT_LLM_PLAYERS: int = 1

    SHOP_COSTS: dict = {
        "DEFENSE": 0,
        "TOOL": 0,
        "EVENT": 0,
        "MANAGEMENT": 0,
        "APT_TOOLS": 0,
        "INSIDER": 0,
    }

    # LLM Settings
    LLM_SSH_HOST: str = "root@gpuhost"
    LLM_SYSTEMD_SERVICE: str = "llama-server"
    MODEL_SEARCH_PATH: str = "/models/"
    ENV: str = "prod"

    @property
    def DEV_MODE(self) -> bool:
        return self.ENV == "dev"

    model_config = {"env_prefix": "", "env_file": ".env"}


settings = Settings()
