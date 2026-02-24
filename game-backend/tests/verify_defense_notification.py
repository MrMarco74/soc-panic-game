import asyncio
import uuid
import sys
import os
import random
from sqlalchemy import select

# Adjust path to include app
sys.path.append(os.path.join(os.getcwd(), "."))

from app.engine.game_engine import GameEngine
from app.models.db_models import GameState, Player, Card, Room, PlayerGameState, Deck, GameLog
from app.database import async_session_factory
from app.config import Settings

async def verify_defense():
    print("DEBUG: Starting verification script...")
    async with async_session_factory() as session:
        # 1. Setup Game
        room_id = uuid.uuid4()
        room = Room(id=room_id, room_code=f"D{random.randint(1000,9999)}", status="PLAYING")
        session.add(room)
        
        gs = GameState(id=uuid.uuid4(), room_id=room_id, phase="ACTION", stats={"sub_phase": "b"})
        # active defense: damage immunity
        gs.stats["damage_immune"] = True
        session.add(gs)
        
        p1 = Player(id=uuid.uuid4(), room_id=room_id, name="SOC", role="SOC", token=f"T{random.randint(1000,9999)}")
        p2 = Player(id=uuid.uuid4(), room_id=room_id, name="APT", role="APT", token=f"T{random.randint(1000,9999)}")
        session.add(p1)
        session.add(p2)
        
        pgs1 = PlayerGameState(player_id=p1.id, game_state_id=gs.id, points=100)
        pgs2 = PlayerGameState(player_id=p2.id, game_state_id=gs.id, points=0)
        session.add(pgs1)
        session.add(pgs2)
        
        # APT Tool Card (Damage)
        card = {
            "id": "apt_attack",
            "title": "Attack",
            "text": ["Damage SOC 10"],
            "tool_class": "IMPACT",
            "cost": 0,
            "effects": [{"type": "point_change", "target": "SOC", "amount": -10}]
        }
        
        await session.commit()
        
        engine = GameEngine(db=session, settings=Settings())
        
        # 2. Play APT Tool
        print("DEBUG: Playing APT tool against Immunity...")
        await engine._play_apt_tool(gs, pgs2, p2, card)
        
        # 3. Verify Log
        # We expect a log with entry_type="defense" saying "Schadensimmunität aktiv"
        result = await session.execute(
            select(GameLog).where(
                GameLog.game_state_id == gs.id,
                GameLog.entry_type == "defense"
            ).order_by(GameLog.timestamp.desc())
        )
        logs = result.scalars().all()
        
        if logs:
            print(f"SUCCESS: Found {len(logs)} defense logs.")
            for log in logs:
                print(f" - {log.message}")
        else:
            print("FAILURE: No defense logs found!")

if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(verify_defense())
