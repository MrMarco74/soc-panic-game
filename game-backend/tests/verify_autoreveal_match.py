import asyncio
import uuid
import os
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import Settings
from app.engine.card_loader import seed_cards
from app.engine.game_engine import GameEngine
from app.models.db_models import Base, Room, Player, PlayerGameState, GameState, Card, GameLog

# Use test DB
TEST_DATABASE_URL = "postgresql+asyncpg://socpanic:socpanic_secret@localhost:5433/socpanic"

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
        # 1. Seed cards (using updated data)
        data_dir = "/home/user/Documents/gitlab/soc-panic_digital/data"
        await seed_cards(db, data_dir)
        print("Cards seeded.")

        # 2. Setup Game
        settings = Settings(DATABASE_URL=TEST_DATABASE_URL)
        unique_code = str(uuid.uuid4())[:6].upper()
        room = Room(room_code=unique_code, status="LOBBY")
        db.add(room)
        await db.flush()

        soc_player = Player(room_id=room.id, name="SOC", role="SOC", token=str(uuid.uuid4()))
        apt_player = Player(room_id=room.id, name="APT", role="APT", token=str(uuid.uuid4()))
        db.add_all([soc_player, apt_player])
        await db.flush()

        game_engine = GameEngine(db, settings)
        gs = await game_engine.setup_game(room.id)
        
        # APT chooses target
        target_id = gs.apt_target_choices[0]["id"]
        await game_engine.apt_choose_target(gs.id, apt_player.id, target_id)
        
        soc_pgs = await _get_pgs(db, gs.id, soc_player.id)
        apt_pgs = await _get_pgs(db, gs.id, apt_player.id)
        
        # Scenario 1: Match Found
        print("\n--- Scenario 1: Match Found ---")
        # Get an APT tool with a known counter
        res = await db.execute(select(Card).where(Card.id == "apt_tool_log_wiper_pro"))
        apt_card = res.scalar_one()
        # Log-Wiper Pro has "Konter: SIEM Integration"
        
        res = await db.execute(select(Card).where(Card.id == "siem-integration"))
        soc_card = res.scalar_one()
        
        apt_item = game_engine._card_to_hand_item(apt_card)
        soc_item = game_engine._card_to_hand_item(soc_card)
        
        apt_pgs.hand = [apt_item]
        stats = dict(gs.stats or {})
        # Put SIEM Integration face-down for SOC
        stats["facedown_cards"] = {str(soc_player.id): [soc_item]}
        gs.stats = stats
        gs.phase = "ACTION"
        stats["sub_phase"] = "b" # APT Attack sub-phase
        await db.commit()
        
        print(f"APT playing '{apt_item['title']}' (Needs {apt_item['footer']})")
        print(f"SOC has '{soc_item['title']}' face-down")
        
        # Before points
        soc_points_before = soc_pgs.points
        
        res_play = await game_engine.play_card(gs.id, apt_player.id, apt_item["instance_id"])
        
        await db.refresh(gs)
        await db.refresh(soc_pgs)
        
        print(f"Sub-phase after play: {gs.stats.get('sub_phase')}")
        print(f"SOC points: {soc_points_before} -> {soc_pgs.points}")
        
        fd = gs.stats.get("facedown_cards", {}).get(str(soc_player.id), [])
        print(f"Facedown cards remaining: {len(fd)}")
        
        if len(fd) == 0 and soc_pgs.points == soc_points_before:
            print("SUCCESS: Attack neutralized and card auto-revealed correctly.")
        else:
            print("FAILURE: Attack not neutralized or card not removed.")

        # Scenario 2: No Match Found (Random non-matching card)
        print("\n--- Scenario 2: No Match Found ---")
        # Reuse Log-Wiper Pro (Needs SIEM Integration)
        apt_item = game_engine._card_to_hand_item(apt_card)
        apt_pgs.hand = [apt_item]
        
        # Give SOC a non-matching face-down card (e.g., Honeypot)
        res_honeypot = await db.execute(select(Card).where(Card.id == "honeypot-netzwerk"))
        honeypot_card = res_honeypot.scalar_one()
        honeypot_item = game_engine._card_to_hand_item(honeypot_card)
        
        stats = dict(gs.stats or {})
        stats["facedown_cards"] = {str(soc_player.id): [honeypot_item]}
        stats["sub_phase"] = "b"
        gs.stats = stats
        await db.commit()
        
        print(f"APT playing '{apt_item['title']}'")
        print(f"SOC has '{honeypot_item['title']}' (RECON counter) face-down")
        
        gs.apt_target_stage = 2
        await db.commit()
        
        soc_points_before = soc_pgs.points
        res_play = await game_engine.play_card(gs.id, apt_player.id, apt_item["instance_id"])
        
        await db.refresh(gs)
        await db.refresh(soc_pgs)
        
        print(f"Sub-phase after play: {gs.stats.get('sub_phase')}")
        print(f"SOC points: {soc_points_before} -> {soc_pgs.points} (Expected deduction)")
        
        fd = gs.stats.get("facedown_cards", {}).get(str(soc_player.id), [])
        print(f"Facedown cards remaining: {len(fd)}")
        
        if len(fd) == 1 and soc_pgs.points < soc_points_before:
            print("SUCCESS: Attack proceeded and non-matching card remained hidden.")
        else:
            print("FAILURE: Attack was incorrectly neutralized or facedown card was revealed.")

        # Scenario 3: Multiple cards, one matches (Matching one is the second one)
        print("\n--- Scenario 3: Multiple cards, one matches ---")
        apt_item = game_engine._card_to_hand_item(apt_card)
        apt_pgs.hand = [apt_item]
        
        # SOC has [Honeypot, SIEM]
        stats = dict(gs.stats or {})
        stats["facedown_cards"] = {str(soc_player.id): [honeypot_item, soc_item]}
        stats["sub_phase"] = "b"
        gs.stats = stats
        await db.commit()
        
        print(f"APT playing '{apt_item['title']}'")
        print(f"SOC has ['{honeypot_item['title']}', '{soc_item['title']}'] face-down")
        
        gs.apt_target_stage = 2
        await db.commit()
        
        soc_points_before = soc_pgs.points
        res_play = await game_engine.play_card(gs.id, apt_player.id, apt_item["instance_id"])
        
        await db.refresh(gs)
        await db.refresh(soc_pgs)
        
        fd = gs.stats.get("facedown_cards", {}).get(str(soc_player.id), [])
        print(f"Facedown cards remaining: {[c['title'] for c in fd]}")
        
        if len(fd) == 1 and fd[0]['id'] == "honeypot-netzwerk" and soc_pgs.points == soc_points_before:
            print("SUCCESS: Correct matching card auto-revealed, non-matching remained.")
        else:
            print("FAILURE: Incorrect auto-reveal result.")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

if __name__ == "__main__":
    asyncio.run(run_verification())
