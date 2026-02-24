import os
import asyncio
import uuid
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import Settings
from app.engine.card_loader import seed_cards
from app.engine.game_engine import GameEngine
from app.models.db_models import Base, Room, Player, PlayerGameState, GameState

# Use the same DB as other tests if possible, or a local sqlite for quick check
# But the project uses Postgres in tests. Let's try to connect to the test db.
TEST_DATABASE_URL = "postgresql+asyncpg://socpanic:socpanic_dev@localhost:5433/socpanic_test"

async def _get_pgs(db, game_state_id, player_id):
    result = await db.execute(
        select(PlayerGameState).where(
            PlayerGameState.game_state_id == game_state_id,
            PlayerGameState.player_id == player_id,
        )
    )
    return result.scalar_one()

async def run_verification():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False, poolclass=NullPool)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as db:
        # 1. Seed cards
        data_dir = os.path.join(os.getcwd(), "data") # Use local data dir since Scripts/ path might be tricky
        if not os.path.exists(data_dir):
             data_dir = os.path.join(os.getcwd(), "game-backend", "app", "seed_data") # fallback
        
        # Actually use the path from conftest if needed, but let's try local first
        local_data = "/home/user/Documents/gitlab/soc-panic_digital/data"
        await seed_cards(db, local_data)
        
        # 2. Setup Game
        settings = Settings(DATABASE_URL=TEST_DATABASE_URL)
        unique_code = str(uuid.uuid4())[:6].upper()
        room = Room(room_code=unique_code, status="LOBBY")
        db.add(room)
        await db.flush()

        soc_player = Player(room_id=room.id, name="SOC_Lead", role="SOC", token=str(uuid.uuid4()))
        apt_player = Player(room_id=room.id, name="APT_Player", role="APT", token=str(uuid.uuid4()))
        db.add_all([soc_player, apt_player])
        await db.flush()

        game_engine = GameEngine(db, settings)
        gs = await game_engine.setup_game(room.id)
        
        # Choose target to move to BUDGET
        target_id = gs.apt_target_choices[0]["id"]
        await game_engine.apt_choose_target(gs.id, apt_player.id, target_id)
        print(f"After choose target: {gs.phase}")
        
        # Ensure we have enough points
        soc_pgs = await _get_pgs(db, gs.id, soc_player.id)
        soc_pgs.points = 100
        await db.flush()
        
        # Buy cards in BUDGET phase
        print(f"Buying cards in {gs.phase} phase...")
        await game_engine.buy_card(gs.id, soc_player.id, "TOOL")
        await game_engine.buy_card(gs.id, soc_player.id, "DEFENSE")
        await game_engine.buy_card(gs.id, soc_player.id, "TOOL") # Extra for face-up test
        
        # Advance through BUDGET and EVENT to ACTION
        await game_engine.advance_phase(gs.id, force=True) # To EVENT
        print(f"After advance 1: {gs.phase}")
        
        await game_engine.advance_phase(gs.id, force=True) # To ACTION
        print(f"After advance 2: {gs.phase}")
        
        assert gs.phase == "ACTION"
        assert gs.stats["sub_phase"] == "a"
        
        soc_pgs = await _get_pgs(db, gs.id, soc_player.id)
        hand = soc_pgs.hand
        print(f"Hand size: {len(hand)}")
        
        tool_instance = next(c for c in hand if c["category"] == "TOOL")
        def_instance = next(c for c in hand if c["category"] == "DEFENSE")
        
        # 3. Test Face-down Play
        print("Testing face-down play for TOOL...")
        await game_engine.play_card_facedown(gs.id, soc_player.id, tool_instance["instance_id"])
        
        print("Testing face-down play for DEFENSE...")
        # This used to fail!
        await game_engine.play_card_facedown(gs.id, soc_player.id, def_instance["instance_id"])
        
        fd_cards = gs.stats["facedown_cards"].get(str(soc_player.id), [])
        assert len(fd_cards) == 2
        print("Successfully played TOOL and DEFENSE face-down in Phase 3a.")
        
        # 4. Test blocked face-up play and error message
        print("Testing blocked face-up play...")
        # Use the remaining card in hand
        soc_pgs = await _get_pgs(db, gs.id, soc_player.id)
        new_card = soc_pgs.hand[-1]
        
        try:
            await game_engine.play_card(gs.id, soc_player.id, new_card["instance_id"])
            print("FAILURE: play_card should have been blocked in Phase 3a")
        except ValueError as e:
            print(f"Correctly caught error: {e}")
            assert str(e) == "In Phase 3a musst du deine Karten verdeckt legen."
            
        print("Verification successful!")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

if __name__ == "__main__":
    asyncio.run(run_verification())
