import asyncio
import uuid
import os
import random
from datetime import datetime, timezone, timedelta
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import Settings
from app.engine.card_loader import seed_cards
from app.engine.game_engine import GameEngine
from app.engine.effect_parser import parse_card_effects, PointChange, DrawCard, RevealCard, ExtraPlay, DiscardCard, PeekDeck, RemoveCard
from app.models.db_models import Base, Room, Player, PlayerGameState, GameState, Card, PendingAction

# Use test DB
TEST_DATABASE_URL = "postgresql+asyncpg://socpanic:socpanic_dev@localhost:5433/socpanic_test"

async def _get_pgs(db, game_state_id, player_id):
    result = await db.execute(
        select(PlayerGameState).where(
            PlayerGameState.game_state_id == game_state_id,
            PlayerGameState.player_id == player_id,
        )
    )
    return result.scalar_one()

async def run_reproduction():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False, poolclass=NullPool)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as db:
        # 1. Seed cards
        data_dir = os.path.join(os.getcwd(), "data")
        if not os.path.exists(data_dir):
             data_dir = "/home/user/Documents/gitlab/soc-panic_digital/data"
        if not os.path.exists(data_dir):
             # Try relative path from test dir
             data_dir = "../../../data"
             
        # Mock seed if path is tricky
        # Or rely on existing DB state? No, better safe.
        try:
             await seed_cards(db, data_dir)
             print("Cards seeded OK.")
        except Exception as e:
             print(f"Warning: Seed failure: {e}")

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
        
        # APT chooses target
        target_id = gs.apt_target_choices[0]["id"]
        await game_engine.apt_choose_target(gs.id, apt_player.id, target_id)

        # Give players tons of points to buy cards
        soc_pgs = await _get_pgs(db, gs.id, soc_player.id)
        soc_pgs.points = 1000
        apt_pgs = await _get_pgs(db, gs.id, apt_player.id)
        apt_pgs.points = 1000
        gs.apt_target_stage = 2
        await db.flush()

        # Buy cards to ensure we refer to valid ones
        # We need an IMPACT tool for APT and a DEFENSE card for SOC
        # We'll just manually add them to hand to avoid RNG
        
        # Find an IMPACT card
        res = await db.execute(select(Card).where(Card.category == "APT_TOOLS", Card.tool_class == "IMPACT").limit(1))
        impact_card = res.scalar_one_or_none()
        if not impact_card:
             print("No IMPACT card found! Aborting.")
             return

        # Find a DEFENSE card
        res_def = await db.execute(select(Card).where(Card.category == "DEFENSE").limit(1))
        defense_card = res_def.scalar_one_or_none()
        
        impact_item = game_engine._card_to_hand_item(impact_card)
        defense_item = game_engine._card_to_hand_item(defense_card)
        
        # Force add to hand
        soc_pgs.hand = [defense_item]
        apt_pgs.hand = [impact_item]
        
        # We also need to mock facedown mechanics? No, skip 3a.
        await db.commit()

        # Advance to ACTION phase
        # 1. Budget -> Event
        await game_engine.advance_phase(gs.id, force=True) 
        # 2. Event -> Action
        await game_engine.advance_phase(gs.id, force=True)
        # 3. Action 3a -> 3b (requires SOC ready)
        soc_pgs.phase_ready = True
        await db.commit()
        await game_engine.advance_phase(gs.id) # 3a -> 3b
        
        await db.refresh(gs)
        print(f"After advance to 3b: Sub: {gs.stats.get('sub_phase')}")
        assert gs.stats["sub_phase"] == "b"

        # Inject fake counter footer for testing
        impact_item["footer"] = "Konter: Firewall"
        gs.apt_target_stage = 2
        await db.commit()
        
        # APT plays IMPACT card
        print(f"APT playing IMPACT card ({impact_item['title']})...")
        print(f"Card details: {impact_item}")
        print(f"Game State Target Card ID: {gs.apt_target_card_id}")
        
        try:
             res = await game_engine.play_card(gs.id, apt_player.id, impact_item["instance_id"])
             print("APT played card.")
        except Exception as e:
             print(f"Play failed: {e}")
             return
        
        await db.refresh(gs)
        print(f"After play: Sub: {gs.stats.get('sub_phase')}")
        
        # Should be 'c' if it wasn't auto-revealed
        # (Assuming no face-down cards)
        if gs.stats.get("sub_phase") != "c":
             print("FAILURE: Did not transition to sub phase c!")
             return
             
        # Check PendingAction
        res_pa = await db.execute(select(PendingAction).where(PendingAction.game_state_id == gs.id, PendingAction.resolved == False, PendingAction.action_type == "counter_window"))
        pa = res_pa.scalar_one_or_none()
        if pa:
            print(f"PendingAction found: {pa.action_type}, resolved={pa.resolved}")
        else:
            print("No PendingAction 'counter_window' found!")

        # SOC plays DEFENSE card (Simulating Counter)
        print(f"SOC playing DEFENSE card ({defense_item['title']})...")
        
        # Check SOC points before
        await db.refresh(soc_pgs)
        print(f"SOC points before: {soc_pgs.points}")
        
        try:
             await game_engine.play_card(gs.id, soc_player.id, defense_item["instance_id"])
             print("SOC played defense.")
        except Exception as e:
             print(f"Defense play failed: {e}")
        
        await db.refresh(gs)
        
        # Check if PA is resolved?
        if pa:
             await db.refresh(pa)
             print(f"PendingAction resolved after defense play? {pa.resolved}")
             
             if not pa.resolved:
                  print("WARNING: PendingAction NOT resolved by playing defense card. Counter failed?")
        
        # Finish SOC response (advance phase to signal done)
        soc_pgs.phase_ready = True
        await db.commit()
        
        # Advance from 3c -> 3b
        res_adv = await game_engine.advance_phase(gs.id)
        
        await db.refresh(gs)
        print(f"After advance from 3c: Sub: {gs.stats.get('sub_phase')}")
        
        # Check Stage
        await db.refresh(gs)
        print(f"Final APT Stage: {gs.apt_target_stage}")
        
        if gs.apt_target_stage > 2:
            print("FAILURE: Stage advanced despite counter/defense play (Target Stage > 2)")
        else:
            print("SUCCESS: Stage did NOT advance (Correct for Counterable Card).")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

if __name__ == "__main__":
    asyncio.run(run_reproduction())
