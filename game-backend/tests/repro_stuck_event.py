import asyncio
import uuid
import sys
import os
import random

# Adjust path to include app
sys.path.append(os.path.join(os.getcwd(), "."))

from app.engine.game_engine import GameEngine
from app.models.db_models import GameState, Player, Card, Room, PlayerGameState, Deck
from app.database import async_session_factory
from app.config import Settings
from sqlalchemy import select

async def repro():
    async with async_session_factory() as session:
        # 1. Setup Game
        room_id = uuid.uuid4()
        room_code = f"E{random.randint(10000, 99999)}"
        room = Room(id=room_id, room_code=room_code, status="PLAYING")
        session.add(room)
        
        # Start in Event Phase (Phase 2)
        gs = GameState(id=uuid.uuid4(), room_id=room_id, phase="EVENT", stats={})
        session.add(gs)
        
        # Players
        p1 = Player(id=uuid.uuid4(), room_id=room_id, name="P1", role="SOC", token=f"T{random.randint(1000,9999)}")
        p2 = Player(id=uuid.uuid4(), room_id=room_id, name="P2", role="APT", token=f"T{random.randint(1000,9999)}")
        session.add(p1)
        session.add(p2)
        
        # Create a non-dice Event Card (can be Management too, logic is same)
        card_id = f"event_card_{random.randint(1000, 9999)}"
        # Force it into one of the decks checked by _start_event_phase
        # We'll put it in MANAGEMENT since that's what the user saw
        deck_m = Deck(id=uuid.uuid4(), game_state_id=gs.id, category="MANAGEMENT", card_ids=[card_id])
        session.add(deck_m)
        
        card = Card(
            id=card_id, 
            category="MANAGEMENT", 
            title="Stuck Card", 
            text=[], 
            cost=0, 
            dice_effect=False # Crucial: No dice effect
        )
        session.add(card)
        
        # Add dummy decks for others to avoid empty deck recycling errors interfering
        session.add(Deck(id=uuid.uuid4(), game_state_id=gs.id, category="EVENT", card_ids=[]))
        session.add(Deck(id=uuid.uuid4(), game_state_id=gs.id, category="INSIDER", card_ids=[]))
        
        await session.commit()
        
        # 2. Run Engine
        settings = Settings()
        engine = GameEngine(db=session, settings=settings)
        
        # Mock random.choice to force MANAGEMENT selection
        # We can't easily mock random inside the instance, but we can ensure only MANAGEMENT has cards?
        # _start_event_phase picks category first, then checks deck. If deck empty, recycles.
        # If we want to guarantee MANAGEMENT, we might need to monkeypatch or just run loop until it picks it.
        # But for repro, let's just make ALL decks point to this card type or retry.
        # Actually easier: The bug is in `_start_event_phase` logic regardless of category.
        # I'll just check if calling `_start_event_phase` leaves `current_event_card` set.
        
        # Let's try to force it by monkeypatching valid categories in the method? No.
        # I'll just run it. If it picks empty EVENT/INSIDER, it might recycle or do nothing.
        # I'll put the card in ALL 3 decks to be sure.
        
        # 2. Run Engine (continued)
        # We need to ensure all decks have the card so whatever category is picked, we test it.
        stmt = select(Deck).where(Deck.game_state_id == gs.id)
        result = await session.execute(stmt)
        decks = result.scalars().all()
        
        for d in decks:
            if d.category in ["EVENT", "INSIDER", "MANAGEMENT"]:
                d.card_ids = [card_id]
                session.add(d)
        
        await session.commit()
        
        engine = GameEngine(db=session, settings=Settings())
        
        print("DEBUG: Starting Event Phase...")
        await engine._start_event_phase(gs)
        await session.commit()
        print("DEBUG: Event Phase finished.")
        
    # Re-running session for execution
    # async with async_session_factory() as session:
    #    gs = await session.get(GameState, gs.id)
    #    # Populate all decks with our card
    #    from sqlalchemy import select
    #    decks = (await session.execute(select(Deck).where(Deck.game_state_id == gs.id))).scalars().all()
    #    for d in decks:
    #        d.card_ids = [card_id]
    #    await session.commit()
    #    
    #    engine = GameEngine(db=session, settings=Settings())
    #    
    #    print("DEBUG: Starting Event Phase...")
    #    await engine._start_event_phase(gs)
    #    print("DEBUG: Event Phase finished.")
        
        # 3. Verify
        # Reload GS stats
        await session.refresh(gs)
        stats = gs.stats or {}
        
        if "current_event_card" in stats:
            print("FAILURE: 'current_event_card' is still present in stats!")
            print(f"Card: {stats['current_event_card'].get('title')}")
        else:
            print("SUCCESS: 'current_event_card' was cleared.")

if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(repro())
