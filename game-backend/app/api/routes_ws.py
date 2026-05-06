import logging
import uuid

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.database import async_session_factory
from app.api.deps import get_settings
from app.engine.game_engine import GameEngine
from app.models.db_models import GameState, Player, Room
from app.recorder import recorder
from app.rooms import room_manager
from app.ws.broadcaster import manager

logger = logging.getLogger(__name__)

RECORDED_ACTIONS = frozenset({
    "play_card", "play_card_facedown", "activate_facedown", "buy_card",
    "advance_phase", "advance_stage", "choose_target", "counter",
    "decline_counter", "dice_roll", "discard",
})

router = APIRouter()


@router.websocket("/ws/{room_code}/{player_id}")
async def websocket_endpoint(
    ws: WebSocket,
    room_code: str,
    player_id: str,
    token: str = Query(...),
):
    await ws.accept()

    settings = Settings()

    # Validate connection
    async with async_session_factory() as db:
        try:
            player = await room_manager.reconnect(db, room_code, uuid.UUID(player_id), token)
        except ValueError as e:
            await ws.send_json({"type": "error", "data": {"message": str(e)}})
            await ws.close()
            return

    manager.connect(room_code, player_id, ws)

    # Send initial state
    async with async_session_factory() as db:
        await manager.broadcast_state(db, room_code)

    try:
        while True:
            data = await ws.receive_json()
            msg_type = data.get("type", "")
            msg_data = data.get("data", {})
            logger.debug("WS: Received message %s from player %s in room %s", msg_type, player_id, room_code)

            async with async_session_factory() as db:
                try:
                    # --- Recording: capture state before action ---
                    snapshot_before = None
                    gs_id_for_rec = None
                    if msg_type in RECORDED_ACTIONS:
                        room_q = await db.execute(
                            select(Room).where(Room.room_code == room_code)
                        )
                        room_obj = room_q.scalar_one_or_none()
                        if room_obj:
                            gs_q = await db.execute(
                                select(GameState).where(
                                    GameState.room_id == room_obj.id
                                )
                            )
                            gs_obj = gs_q.scalar_one_or_none()
                            if gs_obj:
                                gs_id_for_rec = gs_obj.id
                                snapshot_before = await recorder.snapshot(
                                    db, gs_id_for_rec
                                )

                    result = await _handle_message(
                        db, settings, room_code, player_id, msg_type, msg_data
                    )

                    # --- Recording: capture state after action ---
                    if (
                        snapshot_before is not None
                        and gs_id_for_rec is not None
                        and result is not None
                        and not result.get("error")
                    ):
                        snapshot_after = await recorder.snapshot(db, gs_id_for_rec)
                        if snapshot_after:
                            # Determine player role from snapshot
                            p_role = "UNKNOWN"
                            for p in snapshot_before.players:
                                if p.player_id == player_id:
                                    p_role = p.role
                                    break
                            await recorder.record_turn(
                                game_id=str(gs_id_for_rec),
                                player_id=player_id,
                                player_role=p_role,
                                action_type=msg_type,
                                action_data=msg_data,
                                state_before=snapshot_before,
                                state_after=snapshot_after,
                                result=result,
                            )

                    if result and result.get("error"):
                        await ws.send_json({"type": "error", "data": result})
                    else:
                        # NEW: Global Bot Trigger
                        if gs_id_for_rec:
                            async with async_session_factory() as bot_db:
                                bot_engine = GameEngine(bot_db, settings)
                                await bot_engine.run_bot_turns(gs_id_for_rec)

                        # Broadcast updated state using a fresh session
                        async with async_session_factory() as broadcast_db:
                            await manager.broadcast_state(broadcast_db, room_code)

                        # Send specific events
                        if result:
                            if result.get("pending_dice"):
                                await manager.broadcast_event(
                                    room_code, "dice_needed", {
                                        "card": result.get("card"),
                                        "dice_player_id": result.get("dice_player_id"),
                                    }
                                )
                            if result.get("game_over"):
                                if gs_id_for_rec:
                                    await recorder.end_game(str(gs_id_for_rec))
                                await manager.broadcast_event(
                                    room_code, "game_over", result["game_over"]
                                )
                            if result.get("countered"):
                                await manager.broadcast_event(
                                    room_code, "counter_result",
                                    {"countered": True, "card": result.get("counter_card")}
                                )
                except Exception as e:
                    logger.exception("Critical error in WebSocket message handler: %s", e)
                    await ws.send_json({"type": "error", "data": {"message": f"Internal server error: {str(e)}"}})

    except WebSocketDisconnect:
        manager.disconnect(room_code, player_id)
        async with async_session_factory() as db:
            await room_manager.disconnect(db, room_code, uuid.UUID(player_id))
            await manager.broadcast_event(room_code, "player_left", {"player_id": player_id})


async def _handle_message(
    db: AsyncSession,
    settings: Settings,
    room_code: str,
    player_id: str,
    msg_type: str,
    msg_data: dict,
) -> dict:
    """Route incoming WebSocket messages to handlers."""
    try:
        engine = GameEngine(db, settings)
        pid = uuid.UUID(player_id)

        # Get game state
        room_result = await db.execute(select(Room).where(Room.room_code == room_code))
        room = room_result.scalar_one_or_none()
        if not room:
            return {"error": "Room not found"}

        gs_result = await db.execute(select(GameState).where(GameState.room_id == room.id))
        gs = gs_result.scalar_one_or_none()

        # Auto-resolve expired counter windows
        if gs:
            expired = await engine.resolve_expired_counters(gs.id)
            if expired:
                await db.commit()
                for exp in expired:
                    await manager.broadcast_event(
                        room_code, "counter_expired",
                        {"card": exp.get("card", {})},
                    )

        # Spectator guard: spectators can only send ready and spectator_follow
        player_obj = await db.get(Player, pid)
        if player_obj and player_obj.role == "SPECTATOR" and msg_type not in ("ready", "spectator_follow"):
            return {"error": "Zuschauer können keine Spielaktionen durchführen"}

        # Actions that require a running game
        needs_game = msg_type not in ("ready", "pause", "resume", "end_game", "cyrem_select", "cyrem_inject", "cyrem_eval_toggle", "cyrem_notes", "spectator_follow")
        if needs_game and not gs:
            return {"error": "Spiel wurde noch nicht gestartet"}

        if msg_type == "choose_target":
            target_id = msg_data.get("target_card_id")
            await engine.apt_choose_target(gs.id, pid, target_id)
            return {}

        elif msg_type == "advance_phase":
            # Check if player is GM — GM force-advances
            player = await db.get(Player, pid)
            is_gm = player and player.role == "GM"
            result = await engine.advance_phase(gs.id, player_id=pid, force=is_gm)
            return result

        elif msg_type == "buy_card":
            category = msg_data.get("category")
            card = await engine.buy_card(gs.id, pid, category)
            # Send personal event for animation
            await manager.send_personal_event(pid, "card_drawn", {"card": card})
            result = {"card": card}
            if card.get("game_over"):
                result["game_over"] = card["game_over"]
            return result

        elif msg_type == "play_card":
            card_instance_id = msg_data.get("card_instance_id")
            result = await engine.play_card(gs.id, pid, card_instance_id)
            # Broadcast card_played event so opponents see what was played
            player = await db.get(Player, pid)
            if player and result and not result.get("error"):
                card = result.get("card", {})
                await manager.broadcast_event(room_code, "card_played", {
                    "player_name": player.name,
                    "player_role": "APT" if player.role == "APT_LLM" else ("SOC" if player.role == "SOC_LLM" else player.role),
                    "card": card,
                    "effects": result.get("effects", []),
                    "is_hostile": result.get("is_hostile", False),
                })
            return result

        elif msg_type == "play_card_facedown":
            card_instance_id = msg_data.get("card_instance_id")
            result = await engine.play_card_facedown(gs.id, pid, card_instance_id)
            return result

        elif msg_type == "activate_facedown":
            card_instance_id = msg_data.get("card_instance_id")
            result = await engine.activate_facedown_card(gs.id, pid, card_instance_id)
            return result

        elif msg_type == "advance_stage":
            target_stage = msg_data.get("target_stage")
            return await engine.advance_stage(gs.id, pid, target_stage)

        elif msg_type == "counter":
            card_instance_id = msg_data.get("card_instance_id")
            return await engine.attempt_counter(gs.id, pid, card_instance_id)

        elif msg_type == "decline_counter":
            return await engine.decline_counter(gs.id)

        elif msg_type == "dice_roll":
            roll = msg_data.get("roll")
            result = await engine.resolve_dice(gs.id, roll, player_id=pid)
            await manager.broadcast_event(room_code, "dice_result", result)
            return result

        elif msg_type == "discard":
            card_ids = msg_data.get("card_instance_ids", [])
            return await engine.discard_cards(gs.id, pid, card_ids)

        elif msg_type == "use_emergency_credit":
            return await engine.use_emergency_credit(gs.id, pid)

        elif msg_type == "cyrem_select":
            scenario_id = msg_data.get("scenario_id")
            room.active_scenario_id = scenario_id
            await db.commit()
            return {}

        elif msg_type == "cyrem_inject":
            from app.models.db_models import GameLog
            text = msg_data.get("text", "")[:2000]  # Limit message length
            if gs:
                log = GameLog(
                    game_state_id=gs.id,
                    entry_type="cyrem",
                    message=f"[CYREM Inject] {text}",
                    visible_to=["GM", "CYREM"],
                )
                db.add(log)
                await db.commit()
            return {}

        elif msg_type == "cyrem_eval_toggle":
            key = msg_data.get("key")
            value = msg_data.get("value")
            checklist = dict(room.eval_checklist or {})
            checklist[key] = value
            room.eval_checklist = checklist
            await db.commit()
            return {}

        elif msg_type == "cyrem_notes":
            room.cyrem_notes = msg_data.get("text", "")[:5000]  # Limit notes length
            await db.commit()
            return {}

        elif msg_type == "ready":
            # Toggle ready state
            player = await db.get(Player, pid)
            if not player:
                return {"error": "Player not found"}
            player.ready = not player.ready
            await db.flush()

            # Check if all players are ready (need at least SOC + APT)
            from sqlalchemy.orm import selectinload
            room_result = await db.execute(
                select(Room).where(Room.room_code == room_code)
                .options(selectinload(Room.players))
                .with_for_update()
            )
            fresh_room = room_result.scalar_one()
            players = fresh_room.players
            has_soc = any(p.role in ("SOC", "SOC_LLM") for p in players)
            has_apt = any(p.role in ("APT", "APT_LLM") for p in players)
            all_ready = all(p.ready for p in players if p.role in ("SOC", "SOC_LLM", "APT", "APT_LLM"))

            if has_soc and has_apt and all_ready and fresh_room.status == "LOBBY":
                # Auto-start the game
                fresh_room.status = "IN_GAME"
                engine = GameEngine(db, settings)
                await engine.setup_game(fresh_room.id)
                await db.commit()

                # Start recording
                gs_q = await db.execute(
                    select(GameState).where(GameState.room_id == fresh_room.id)
                )
                gs_for_rec = gs_q.scalar_one_or_none()
                if gs_for_rec:
                    player_ids = [str(p.id) for p in players if p.role in ("SOC", "APT")]
                    logger.debug("Starting recorder for game %s", gs_for_rec.id)
                    await recorder.start_game(
                        str(gs_for_rec.id), room_code, player_ids
                    )
                    logger.debug("Recorder started.")

                return {"auto_started": True}

            await db.commit()
            return {"ready": player.ready}

        elif msg_type == "end_game":
            if gs:
                await recorder.end_game(str(gs.id))
                gs.phase = "GAME_OVER"
                gs.winner = "NONE"
                gs.win_reason = "game_ended_by_player"
                room.status = "FINISHED"
                await db.commit()
                await manager.broadcast_event(
                    room_code, "game_over",
                    {"winner": "NONE", "reason": "Spiel wurde manuell beendet."},
                )
            return {}

        elif msg_type == "pause":
            room.paused = True
            await db.commit()
            await manager.broadcast_event(room_code, "game_paused", {})
            return {}

        elif msg_type == "resume":
            room.paused = False
            await db.commit()
            await manager.broadcast_event(room_code, "game_resumed", {})
            return {}

        elif msg_type == "spectator_follow":
            side = msg_data.get("side", "GLOBAL")
            if side not in ("GLOBAL", "SOC", "APT"):
                return {"error": f"Ungültige Perspektive: {side}"}
            manager.set_spectator_follow(room_code, player_id, side)
            # Send updated view to just this player
            async with async_session_factory() as follow_db:
                await manager.broadcast_state_to_player(follow_db, room_code, player_id)
            return {"follow_side": side}

        else:
            return {"error": f"Unknown message type: {msg_type}"}

        return result
    except ValueError as e:
        logger.warning("Validation error in game action: %s", e)
        return {"error": True, "message": str(e)}
    except Exception as e:
        logger.exception("Unexpected error in game action: %s", e)
        return {"error": True, "message": f"Server-Fehler: {str(e)}"}
