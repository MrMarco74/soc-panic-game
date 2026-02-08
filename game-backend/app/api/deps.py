from app.config import Settings, settings
from app.database import get_db
from app.ws.broadcaster import ConnectionManager, manager


def get_settings() -> Settings:
    return settings


def get_manager() -> ConnectionManager:
    return manager
