import asyncio
import uuid
import sys
import os
import random
from sqlalchemy import select

# Adjust path to include app
sys.path.append(os.path.join(os.getcwd(), "."))

from app.engine.game_engine import GameEngine
from app.models.db_models import GameState, Player, Card, Room, PlayerGameState, Deck, PendingAction
from app.database import async_session_factory
from app.config import Settings

async def repro():
    print("DEBUG: Starting reproduction script...")
    async with async_session_factory() as session:
        # 1. Setup Game
        room_id = uuid.uuid4()
        room = Room(id=room_id, room_code=f"P{random.randint(1000,9999)}", status="PLAYING")
        session.add(room)
        
        gs = GameState(id=uuid.uuid4(), room_id=room_id, phase="EVENT", stats={})
        session.add(gs)
        
        p1 = Player(id=uuid.uuid4(), room_id=room_id, name="SOC", role="SOC", token=f"T{random.randint(1000,9999)}")
        session.add(p1)
        
        pgs1 = PlayerGameState(player_id=p1.id, game_state_id=gs.id, points=50) # Start with 50
        session.add(pgs1)
        
        # Event Card (Positive Effect)
        # "SOC gains 10 points"
        # Since 'cost' is usually negative for gain, or we use negative cost for gain?
        # Wait, the card parsing logic usually treats "cost" as "cost to play".
        # For events, "cost" in DB often maps to the effect amount if simple.
        # Let's check how "Gain 10 points" is usually represented.
        # If I use 'cost': -10, then ParseCardEffects should see it as "Gain 10".
        
        card = Card(
            id=f"pos_event_{random.randint(1000,9999)}",
            category="EVENT",
            title="Positive Vibes",
            text=["Aktiver Spieler erhält 10 Punkte"],
            cost=0,
            dice_effect=True # Requires dice
        )
        session.add(card)
        
        # Pending Action for Dice Roll
        pa = PendingAction(
            id=uuid.uuid4(),
            game_state_id=gs.id,
            action_type="dice_roll",
            data={
                "card": {"id": card.id, "cost": 0, "text": ["Aktiver Spieler erhält 10 Punkte"], "effects": []},
                "played_by": str(p1.id),
                "is_event_phase": True
            },
            resolved=False
        )
        session.add(pa)
        
        await session.commit()
        
        engine = GameEngine(db=session, settings=Settings())
        
        # 2. Resolve Dice
        print("DEBUG: Resolving dice roll...")
        # Resolve with a roll using the pending action ID
        await engine.resolve_dice(gs.id, pa.id)
        
        # 3. Verify Points
        # SOC should have gained 10 points (50 -> 60) + dice result (let's say 0 for now or whatever dice adds)
        # Actually resolve_dice adds the dice roll result to points too.
        # But we want to check if the CARD EFFECT (+10) is applied.
        
        await session.refresh(pgs1)
        print(f"DEBUG: SOC Points: {pgs1.points}")
        
        # If the dice roll was for "ACTIVE" (SOC), they get dice points.
        # The base card effect (+10) should ALSO be applied.
        # If points are just ~50 + dice (1-6), then effect was ignored.
        # If points are ~60 + dice, then effect worked.
        
        if pgs1.points >= 60:
             print("SUCCESS: Points increased significantly (Effect applied).")
        else:
             print("FAILURE: Points did not increase correctly (Effect ignored).")

if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(repro())
