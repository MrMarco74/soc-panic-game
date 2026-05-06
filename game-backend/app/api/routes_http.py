import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import HTMLResponse, FileResponse
import os
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import Settings
from app.database import get_db
from app.api.deps import get_settings
from app.models.db_models import Card, CyremScenario, Player, Room
from app.engine.game_engine import GameEngine
from app.services.llm_service import llm_service
from app.models.schemas import (
    CardListResponse,
    CardResponse,
    CyremScenarioResponse,
    RoomCreate,
    RoomCreatedResponse,
    RoomJoin,
    RoomJoinedResponse,
    RoomResponse,
    PlayerResponse,
    BotAdd,
)
from app.rooms import room_manager
from app.ws.broadcaster import manager
from app.database import async_session_factory

router = APIRouter(prefix="/api")

# Explicit routes for serving the frontend from the local repo path
MOCKUPS_PATH = "/home/user/Documents/gitlab/soc-panic_digital/mockups"

@router.get("/", include_in_schema=False)
async def serve_index():
    file_path = os.path.join(MOCKUPS_PATH, "index.html")
    if os.path.exists(file_path):
        return FileResponse(file_path, headers={"Cache-Control": "no-cache, no-store, must-revalidate"})
    raise HTTPException(status_code=404)

@router.get("/room/{code}", include_in_schema=False)
async def serve_room(code: str):
    file_path = os.path.join(MOCKUPS_PATH, "index.html")
    if os.path.exists(file_path):
        return FileResponse(file_path, headers={"Cache-Control": "no-cache, no-store, must-revalidate"})
    raise HTTPException(status_code=404)


@router.post("/rooms", response_model=RoomCreatedResponse)
async def create_room(body: RoomCreate, db: AsyncSession = Depends(get_db)):
    try:
        code, player_id, token = await room_manager.create_room(db, body.name, body.role, body.ai_difficulty)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return RoomCreatedResponse(room_code=code, player_id=str(player_id), token=token)


@router.post("/rooms/{code}/join", response_model=RoomJoinedResponse)
async def join_room(code: str, body: RoomJoin, db: AsyncSession = Depends(get_db)):
    try:
        player_id, token = await room_manager.join_room(db, code, body.name, body.role)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return RoomJoinedResponse(player_id=str(player_id), token=token)
@router.post("/rooms/{code}/bot", response_model=dict)
async def add_bot(code: str, body: BotAdd, db: AsyncSession = Depends(get_db)):
    try:
        player_id = await room_manager.add_bot(db, code, body.role, body.difficulty)
        # Broadcast the updated player list
        async with async_session_factory() as bcast_db:
            await manager.broadcast_state(bcast_db, code)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"player_id": str(player_id), "status": "bot_added"}


@router.get("/rooms/{code}", response_model=RoomResponse)
async def get_room(code: str, db: AsyncSession = Depends(get_db)):
    try:
        room = await room_manager.get_room_with_players(db, code)
        
        # Build state dict manually
        gs_dict = None
        if room.game_state:
            gs_dict = {
                "winner": str(room.game_state.winner) if room.game_state.winner else None,
                "win_reason": str(room.game_state.win_reason) if room.game_state.win_reason else None,
                "round_number": int(room.game_state.round_number) if room.game_state.round_number else 1,
                "phase": str(room.game_state.phase) if room.game_state.phase else "SETUP",
            }
        
        return RoomResponse(
            room_code=room.room_code,
            status=room.status,
            host_player_id=str(room.host_player_id) if room.host_player_id else None,
            players=[
                PlayerResponse(
                    id=str(p.id),
                    name=p.name,
                    role=p.role,
                    connected=p.connected,
                    is_bot=p.is_bot,
                )
                for p in room.players
            ],
            game_state=gs_dict
        )
    except Exception as e:
        import traceback
        print(f"ERROR in get_room: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/rooms/{code}/start")
async def start_game(
    code: str,
    player_id: str = Query(...),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    try:
        await room_manager.start_game(db, code, uuid.UUID(player_id), settings)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    # Broadcast the new IN_GAME state to all connected WebSocket clients
    async with async_session_factory() as bcast_db:
        await manager.broadcast_state(bcast_db, code)
    return {"status": "started"}
@router.post("/rooms/{code}/advance")
async def advance_room_phase(
    code: str,
    player_id: str = Query(...),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    try:
        room_q = await db.execute(
            select(Room).where(Room.room_code == code).options(selectinload(Room.game_state))
        )
        room = room_q.scalar_one_or_none()
        if not room or not room.game_state:
            raise HTTPException(status_code=404, detail="Game not found")
        
        engine = GameEngine(db, settings)
        result = await engine.advance_phase(room.game_state.id, uuid.UUID(player_id))
        
        async with async_session_factory() as bcast_db:
            await manager.broadcast_state(bcast_db, code)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/cards", response_model=CardListResponse)
async def list_cards(
    category: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    query = select(Card)
    if category:
        query = query.where(Card.category == category)
    result = await db.execute(query)
    cards = result.scalars().all()
    return CardListResponse(
        cards=[_card_to_response(c) for c in cards],
        total=len(cards),
    )


@router.get("/cards/{card_id}", response_model=CardResponse)
async def get_card(card_id: str, db: AsyncSession = Depends(get_db)):
    card = await db.get(Card, card_id)
    if not card:
        raise HTTPException(status_code=404, detail="Karte nicht gefunden")
    return _card_to_response(card)


@router.get("/cyrem/scenarios")
async def list_cyrem_scenarios(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(CyremScenario))
    scenarios = result.scalars().all()
    return [_scenario_to_response(s) for s in scenarios]


@router.get("/cyrem/scenarios/{scenario_id}", response_model=CyremScenarioResponse)
async def get_cyrem_scenario(scenario_id: str, db: AsyncSession = Depends(get_db)):
    scenario = await db.get(CyremScenario, scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail="Szenario nicht gefunden")
    return _scenario_to_response(scenario)



@router.post("/llm/start")
async def start_llm():
    try:
        await llm_service.start()
        return {"status": "starting"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/llm/stop")
async def stop_llm():
    try:
        await llm_service.stop()
        return {"status": "stopping"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/llm/status")
async def get_llm_status():
    return await llm_service.get_status()


@router.get("/llm/models")
async def list_llm_models():
    return await llm_service.list_models()


@router.post("/llm/load")
async def load_llm_model(model_name: str = Query(...)):
    try:
        await llm_service.load_model(model_name)
        return {"status": "reloading", "model": model_name}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def _card_to_response(card: Card) -> CardResponse:
    return CardResponse(
        id=card.id,
        category=card.category,
        title=card.title,
        icon=card.icon,
        cost=card.cost,
        text=card.text or [],
        footer=card.footer,
        card_type=card.card_type,
        is_free_card=card.is_free_card,
        tool_class=card.tool_class,
        requires_target_stage=card.requires_target_stage,
        synergy_with=card.synergy_with,
        dice_effect=card.dice_effect,
        slug=card.slug,
    )


def _scenario_to_response(s: CyremScenario) -> CyremScenarioResponse:
    return CyremScenarioResponse(
        id=s.id,
        title=s.title,
        icon=s.icon,
        scenario=s.scenario or [],
        learning_goals=s.learning_goals or [],
        team_actions=s.team_actions or [],
        moderator_actions=s.moderator_actions or [],
        injects=s.injects or [],
        evaluation=s.evaluation or [],
    )
