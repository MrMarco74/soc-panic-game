import asyncio
import uuid
import sys
import os
import random
from sqlalchemy import select

# Adjust path to include app
sys.path.append(os.path.join(os.getcwd(), "."))

from app.engine.game_engine import GameEngine
from app.models.db_models import GameState, Player, Card, Room, PlayerGameState, Deck
from app.database import async_session_factory
from app.config import Settings

async def verify_fix():
    print("DEBUG: Starting verification script...")
    async with async_session_factory() as session:
        # 1. Setup Game
        room_id = uuid.uuid4()
        room_code = f"E{random.randint(10000, 99999)}"
        room = Room(id=room_id, room_code=room_code, status="PLAYING")
        session.add(room)
        
        # Start in BUDGET Phase to transition INTO Event
        gs = GameState(id=uuid.uuid4(), room_id=room_id, phase="BUDGET", stats={})
        session.add(gs)
        
        # Players
        p1 = Player(id=uuid.uuid4(), room_id=room_id, name="P1", role="SOC", token=f"T{random.randint(1000,9999)}")
        p2 = Player(id=uuid.uuid4(), room_id=room_id, name="P2", role="APT", token=f"T{random.randint(1000,9999)}")
        session.add(p1)
        session.add(p2)
        
        # Create a non-dice Event Card
        card_id = f"event_card_{random.randint(1000, 9999)}"
        card = Card(
            id=card_id, 
            category="EVENT", 
            title="Visible Card", 
            text=[], 
            cost=0, 
            dice_effect=False
        )
        session.add(card)
        
        # Add decks pointing to this card
        deck_e = Deck(id=uuid.uuid4(), game_state_id=gs.id, category="EVENT", card_ids=[card_id])
        deck_i = Deck(id=uuid.uuid4(), game_state_id=gs.id, category="INSIDER", card_ids=[card_id])
        deck_m = Deck(id=uuid.uuid4(), game_state_id=gs.id, category="MANAGEMENT", card_ids=[card_id])
        session.add(deck_e)
        session.add(deck_i)
        session.add(deck_m)
        
        await session.commit()
        
        engine = GameEngine(db=session, settings=Settings())
        
        # 2. Advance to EVENT Phase manually (or via advance_phase if we want to test fully)
        # advance_phase requires players to be ready. Let's force it.
        print("DEBUG: Advancing to EVENT phase (Force)...")
        res = await engine.advance_phase(gs.id, force=True)
        # Note: advance_phase will set phase to EVENT and call _start_phase -> _start_event_phase
        
        # Reload GS
        await session.refresh(gs)
        print(f"DEBUG: Current Phase: {gs.phase}")
        
        # 3. Check readability of event card
        stats = gs.stats or {}
        if "current_event_card" in stats:
            print("SUCCESS: 'current_event_card' is visible during EVENT phase.")
        else:
            print("FAILURE: 'current_event_card' is missing during EVENT phase!")
            return

        # 4. Advance to NEXT phase (ACTION)
        print("DEBUG: Advancing to NEXT phase (Force)...")
        # Trigger advance_phase again. This is where the cleanup should happen.
        # We need to make sure the phase logic considers EVENT -> ACTION
        # Phase order: BUDGET -> EVENT -> ACTION -> CLEANUP
        res = await engine.advance_phase(gs.id, force=True)
        
        await session.refresh(gs)
        print(f"DEBUG: New Phase: {gs.phase}")
        
        # 5. Verify cleanup
        stats = gs.stats or {}
        if "current_event_card" not in stats:
            print("SUCCESS: 'current_event_card' was cleared after leaving EVENT phase.")
        else:
            print("FAILURE: 'current_event_card' is still present after phase change!")

if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(verify_fix())
