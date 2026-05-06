import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import async_session_factory, engine
from app.engine.card_loader import seed_cards, seed_cyrem
from app.models.db_models import Base
from app.api.routes_http import router as http_router
from app.api.routes_ws import router as ws_router
from app.recorder import recorder


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_factory() as db:
        from sqlalchemy import select, func
        from app.models.db_models import Card

        result = await db.execute(select(func.count()).select_from(Card))
        card_count = result.scalar()

        # Always run seed_cards to allow for updates/expansions (idempotent)
        data_dir = settings.CARD_DATA_DIR
        if os.path.exists(data_dir):
            count = await seed_cards(db, data_dir)
            if count > 0:
                print(f"Seeded/Updated {count} cards")

        # Try multiple cyrem paths
        cyrem_paths = [
            os.path.join(data_dir, "cyrem_trainings.json"),
            os.path.join(os.path.dirname(data_dir), "cyrem_trainings.json"),
        ]
        for path in cyrem_paths:
            if os.path.exists(path):
                count = await seed_cyrem(db, path)
                if count > 0:
                    print(f"Seeded/Updated {count} CYREM scenarios")
                break

    # Store recorder on app state for access
    app.state.recorder = recorder
    print(f"Game recorder initialized, output dir: {recorder.recordings_dir}")

    yield

    # Shutdown
    await engine.dispose()


app = FastAPI(
    title="SOC-PANIC Digital",
    description="Cybersecurity Card Game Backend",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://digital.soc-panic.de",
        "http://localhost",
        "http://localhost:80",
        "http://localhost:3000",
        "http://localhost:8080",
        "http://127.0.0.1",
        "http://192.168.10.92:8080",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(http_router)
app.include_router(ws_router)

# Mount /static for assets (local dev support)
# Use a relative path from the project root or a configured path
mockups_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "mockups")
if os.path.exists(mockups_path):
    app.mount("/static", StaticFiles(directory=mockups_path), name="static")
else:
    # Fallback for Docker environment where mockups might be in a different place
    docker_mockups_path = "/app/mockups"
    if os.path.exists(docker_mockups_path):
        app.mount("/static", StaticFiles(directory=docker_mockups_path), name="static")

@app.get("/health")
async def health():
    return {"status": "ok"}
