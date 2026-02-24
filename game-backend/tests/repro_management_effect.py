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

async def repro():
    async with async_session_factory() as session:
        # 1. Setup Game
        room_id = uuid.uuid4()
        # Room code max 6 chars
        room_code = f"M{random.randint(10000, 99999)}"
        room = Room(id=room_id, room_code=room_code, status="PLAYING")
        session.add(room)
        
        gs = GameState(id=uuid.uuid4(), room_id=room_id, phase="ACTION", stats={"sub_phase": "c"})
        session.add(gs)
        
        # SOC Player
        soc_player_id = uuid.uuid4()
        soc_token = f"TOKEN{random.randint(10000, 99999)}"
        soc_player = Player(id=soc_player_id, room_id=room_id, name="SOC_Tester", role="SOC", token=soc_token)
        session.add(soc_player)
        
        # Card definition (Management Card)
        card_id = f"test_mgmt_{random.randint(10000, 99999)}"
        card_instance_id = f"test_inst_{random.randint(10000, 99999)}"
        
        # Test Case: +10 Points and Draw 1 Management Card
        soc_hand = [{
            "id": card_id,
            "instance_id": card_instance_id,
            "title": "Management Boost",
            "category": "MANAGEMENT",
            "cost": 0,
            "effects": [
                {"type": "point_change", "target": "SOC", "amount": 10},
                {"type": "draw_card", "count": 1, "from": "MANAGEMENT"}
            ]
        }]
        
        # Create Deck for drawing
        deck_card_id = f"mgmt_deck_{random.randint(10000, 99999)}"
        deck = Deck(
            id=uuid.uuid4(),
            game_state_id=gs.id,
            category="MANAGEMENT",
            card_ids=[deck_card_id]
        )
        session.add(deck)
        
        deck_card = Card(id=deck_card_id, category="MANAGEMENT", title="Drawn Mgmt", text=[], cost=0)
        session.add(deck_card)
        
        # Player Game States
        soc_pgs = PlayerGameState(
            id=uuid.uuid4(),
            game_state_id=gs.id,
            player_id=soc_player_id,
            points=50,
            hand=soc_hand,
            played_cards=[]
        )
        session.add(soc_pgs)
        
        await session.commit()
        
        # 2. Run Engine
        settings = Settings()
        engine = GameEngine(db=session, settings=settings)
        
        print(f"DEBUG: Initial SOC Points: 50")
        
        # Simulate SOC playing the card
        try:
            print("DEBUG: SOC playing Management card...")
            result = await engine.play_card(gs.id, soc_player.id, card_instance_id)
            print("DEBUG: Card played successfully.")
        except Exception as e:
            print(f"ERROR: Play card failed: {e}")
            import traceback
            traceback.print_exc()
            return

        # 4. Verify Effects
        # Reload state
        await session.refresh(soc_pgs)
        
        new_points = soc_pgs.points
        # SOC started with 1 card (played it), so hand should be 0 + 1 drawn = 1
        new_hand_size = len(soc_pgs.hand)
        
        print(f"DEBUG: Final SOC Points: {new_points}")
        print(f"DEBUG: Final SOC Hand Size: {new_hand_size}")
        
        success = True
        if new_points != 60:
            print(f"FAILURE: SOC points are {new_points}, expected 60 (+10 points).")
            success = False
        else:
            print("SUCCESS: SOC gained 10 points.")
            
        if new_hand_size != 1:
             print(f"FAILURE: SOC hand size is {new_hand_size}, expected 1 (drawn card).")
             success = False
        else:
             print("SUCCESS: SOC drew 1 card.")
             
        if success:
            print("ALL TESTS PASSED")

if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(repro())
