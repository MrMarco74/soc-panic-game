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
        settings = Settings()
        engine = GameEngine(db=session, settings=settings)

        # 1. Setup Game
        room_id = uuid.uuid4()
        # Room code max 6 chars
        room_code = f"T{random.randint(10000, 99999)}"
        room = Room(id=room_id, room_code=room_code, status="PLAYING")
        session.add(room)
        
        gs = GameState(id=uuid.uuid4(), room_id=room_id, phase="ACTION", round_number=1)
        # Set sub-phase to 'b' (APT Action Phase)
        gs.stats = {"sub_phase": "b"}
        session.add(gs)
        
        # APT Player
        apt_player_id = uuid.uuid4()
        apt_token = f"TOKEN{random.randint(10000, 99999)}"
        apt_player = Player(id=apt_player_id, room_id=room_id, name="APT_Tester", role="APT", token=apt_token)
        session.add(apt_player)
        
        # SOC Player (target for points)
        soc_player_id = uuid.uuid4()
        soc_token = f"TOKEN{random.randint(10000, 99999)}"
        soc_player = Player(id=soc_player_id, room_id=room_id, name="SOC_Target", role="SOC", token=soc_token)
        session.add(soc_player)
        
        # 2. Setup initial state
        # Create a mock card for APT: "Attack" - Cost 0, Effect: SOC loses 10 points
        card_id = "apt_attack_card"
        card_instance_id = str(uuid.uuid4())
        
        apt_hand = [{
            "id": card_id,
            "instance_id": card_instance_id,
            "title": "APT Attack",
            "category": "APT_TOOLS",
            "cost": 0,
            "effects": [
                {"type": "point_change", "target": "SOC", "amount": -10},
                {"type": "draw_card", "count": 1, "from": "APT_TOOLS"}
            ]
        }]
        
        # Create Deck
        deck_card_id = "test_deck_card"
        deck = Deck(
            id=uuid.uuid4(),
            game_state_id=gs.id,
            category="APT_TOOLS",
            card_ids=[deck_card_id]
        )
        session.add(deck)
        
        # We need the card definition in DB for the draw to work effectively if it checks Card table, 
        # but usually decks just store IDs. GameEngine might load the card though.
        # Let's add a dummy card to be safe.
        deck_card = Card(id=deck_card_id, category="APT_TOOLS", title="Drawn Card", text=[], cost=0)
        session.add(deck_card)
        
        # Player Game States
        apt_pgs = PlayerGameState(
            id=uuid.uuid4(),
            game_state_id=gs.id,
            player_id=apt_player_id,
            points=100,
            hand=apt_hand,
            played_cards=[]
        )
        session.add(apt_pgs)
        
        soc_pgs = PlayerGameState(
            id=uuid.uuid4(),
            game_state_id=gs.id,
            player_id=soc_player_id,
            points=100,
            hand=[]
        )
        session.add(soc_pgs)
        
        await session.commit()

        print(f"DEBUG: Initial SOC Points: 100")

        # 3. Simulate APT playing the card
        try:
            print("DEBUG: APT playing card...")
            result = await engine.play_card(gs.id, apt_player.id, card_instance_id)
            print("DEBUG: Card played successfully.")
        except Exception as e:
            print(f"ERROR: Play card failed: {e}")
            import traceback
            traceback.print_exc()
            return

        # 4. Verify Effects
        # Reload state
        await session.refresh(soc_pgs)
        await session.refresh(apt_pgs)
        
        new_points = soc_pgs.points
        # APT started with 1 card (played it), so hand should be 0 + 1 drawn = 1
        new_hand_size = len(apt_pgs.hand)
        
        print(f"DEBUG: Final SOC Points: {new_points}")
        print(f"DEBUG: Final APT Hand Size: {new_hand_size}")
        
        success = True
        if new_points != 90:
            print(f"FAILURE: SOC points are {new_points}, expected 90.")
            success = False
        else:
            print("SUCCESS: SOC lost 10 points.")
            
        if new_hand_size != 1:
             print(f"FAILURE: APT hand size is {new_hand_size}, expected 1 (drawn card).")
             success = False
        else:
             print("SUCCESS: APT drew 1 card.")
             
        if success:
            print("ALL TESTS PASSED")

if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(repro())
