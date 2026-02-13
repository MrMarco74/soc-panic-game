import asyncio
import os
import sys

# Add /app to python path to find app module
sys.path.append("/app")

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, update
from app.models.db_models import PlayerGameState

# Default to internal docker URL if not set
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+asyncpg://socpanic:socpanic_secret@db/socpanic")

async def fix():
    print(f"Connecting to {DATABASE_URL}...")
    engine = create_async_engine(DATABASE_URL)
    async_session = sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    
    async with async_session() as session:
        print("Resetting phase_ready for all players...")
        # Find players who are ready
        result = await session.execute(select(PlayerGameState).where(PlayerGameState.phase_ready == True))
        players = result.scalars().all()
        
        count = 0
        for p in players:
            p.phase_ready = False
            count += 1
            
        await session.commit()
        print(f"Reset {count} players to Not Ready.")

if __name__ == "__main__":
    asyncio.run(fix())
