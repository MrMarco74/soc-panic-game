import asyncio
import logging
from sqlalchemy import text
from app.database import engine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def migrate():
    async with engine.begin() as conn:
        logger.info("Starting database migration...")
        
        # Check if is_bot column exists
        res = await conn.execute(text("SELECT column_name FROM information_schema.columns WHERE table_name='players' AND column_name='is_bot';"))
        if not res.fetchone():
            logger.info("Adding column 'is_bot' to 'players' table...")
            await conn.execute(text("ALTER TABLE players ADD COLUMN is_bot BOOLEAN DEFAULT FALSE;"))
        
        # Check if bot_difficulty column exists
        res = await conn.execute(text("SELECT column_name FROM information_schema.columns WHERE table_name='players' AND column_name='bot_difficulty';"))
        if not res.fetchone():
            logger.info("Adding column 'bot_difficulty' to 'players' table...")
            await conn.execute(text("ALTER TABLE players ADD COLUMN bot_difficulty VARCHAR;"))

        # Check if ai_difficulty column exists in rooms table
        res = await conn.execute(text("SELECT column_name FROM information_schema.columns WHERE table_name='rooms' AND column_name='ai_difficulty';"))
        if not res.fetchone():
            logger.info("Adding column 'ai_difficulty' to 'rooms' table...")
            await conn.execute(text("ALTER TABLE rooms ADD COLUMN ai_difficulty VARCHAR;"))

        # Check if effects column exists in cards table
        res = await conn.execute(text("SELECT column_name FROM information_schema.columns WHERE table_name='cards' AND column_name='effects';"))
        if not res.fetchone():
            logger.info("Adding column 'effects' to 'cards' table...")
            await conn.execute(text("ALTER TABLE cards ADD COLUMN effects JSONB DEFAULT '[]'::jsonb;"))
            
        logger.info("Migration completed successfully.")

if __name__ == "__main__":
    asyncio.run(migrate())
